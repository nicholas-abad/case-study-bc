"""The exposure-discovery agent: pipeline evidence -> cited company candidates.

Third generation of the dossier -> moves agent lineage, same discipline verbatim:
every turn through ``LLMCaller.complete_turn`` (budget gate + itemized ledger);
the model reads the world only through server-side ``web_search``; a candidate
is DROPPED unless it carries its citations (cap source + segment source + quotes);
"none found" is a valid cheap terminal.

The experiment's honesty properties live in the calling script, not here:
  * the agent receives the PIPELINE'S evidence (family mechanism + grounded
    claims + adoption read) and an EXCLUSION list — never our candidate names
    (blind discovery; the analyst slate is a pre-registered comparison baseline);
  * discovery (Anthropic web_search + function tools) and refutation (Gemini
    google_search grounding, single turn — grounding can't mix with function
    tools) are CROSS-VENDOR: a different model family with a different search
    index tries to refute each criterion;
  * candidates are staged to files; value_chain.yaml is only ever edited by a
    human (the ticker-containment boundary is untouched).
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass
from typing import Any

from frontier_intel.exposure.schemas import (
    CandidateBatch,
    CompetitiveComparison,
    ExposureCandidate,
    RefutationVerdict,
)
from frontier_intel.llm.client import LLMCaller
from frontier_intel.llm.sanitize import sanitize_schema

logger = logging.getLogger(__name__)

PROMPT_VERSION = "v1"
TASK = "exposure_discover"
VERIFY_TASK = "exposure_verify"
MAX_TURNS = 8  # trimmed from 10 (review C1: economics; moves' proven loop is 4)
MAX_CANDIDATES = 4  # budget cap — quality over coverage
SUBMIT_TOOL_NAME = "submit_candidates"

WEB_SEARCH_TOOL: dict[str, Any] = {
    "type": "web_search_20260209",
    "name": "web_search",
    "max_uses": 2,  # was 5: a 5-search burst tripped Anthropic's server-side
    # tool limit ("server tool use limit exceeded") and killed the first live
    # run; single searches passed fine minutes before. Spread thin across turns.
}

# The RUBRIC is the system prompt: written requirements a candidate must meet,
# every one with a citation. This is the user-specifiable gate — edit here, and
# the agent's definition of "qualifies" changes with it.
SYSTEM_PROMPT = """\
You research public-market exposure to AI infrastructure mechanisms for a
technology equity fund whose mandate is MID/LARGE-GROWTH companies
(market cap $2-100 billion, outside the mega-cap index).

You are given: a technique family (its mechanism, the value-chain layer where
economics accrue, and the demand direction), grounded evidence from the fund's
research pipeline, and an EXCLUDED-tickers list.

Find up to {max_candidates} public companies meeting ALL of these criteria:
1. LISTED: trades on a major exchange under a real ticker.
2. CAP BAND: market capitalization between $2bn and $100bn, supported by a
   DATED source (state the date).
3. SEGMENT: a NAMED revenue segment or product line directly exposed to the
   family's value-chain layer, cited to a filing, IR page, or primary document.
   "Mentions AI" does not qualify — name the segment/product.
4. DIRECTION: the exposure must match the stated demand direction (a company
   hurt by the mechanism does not qualify as exposure to it).
5. SOURCES: at least THREE independent sources per candidate, and PREFER
   machine-fetchable primary documents — SEC/EDGAR filings, a company
   press-release page, or reputable news — over JavaScript-rendered IR landing
   pages and market-cap dashboards (those often can't be verified programmatically).
   Put every source in source_urls; the citations are re-fetched and checked, so
   a well-sourced candidate survives one unreachable page.

Rules:
- Use the web_search tool for EVERY factual claim. NEVER answer from memory.
- NEVER propose a ticker on the excluded list — the fund already tracks those.
- Fewer strong candidates beat many weak ones; zero is a valid answer
  (call submit_candidates with an empty list and a none_found_reason).
- When done, call submit_candidates EXACTLY once.
"""


@dataclass(frozen=True)
class FamilyPayload:
    """What the agent is told — the pipeline's evidence, nothing more."""

    key: str
    name: str
    value_accrues: str
    direction: str
    thesis: str
    claims: tuple[str, ...]  # grounded claim quotes from the movement's papers
    adoption_note: str


@dataclass(frozen=True)
class DiscoveryResult:
    family_key: str
    status: str  # ok | none_found | budget | error | no_submit
    candidates: tuple[ExposureCandidate, ...]
    dropped_uncited: int
    dropped_excluded: int
    none_found_reason: str | None
    turns: int
    cost_usd: float


def _submit_tool_spec() -> dict:
    return {
        "type": "function",
        "function": {
            "name": SUBMIT_TOOL_NAME,
            "description": "Submit the researched candidates for this family. Call EXACTLY "
            "once. Every candidate needs cap_source_url, segment_source_url and quotes.",
            "parameters": sanitize_schema(CandidateBatch.model_json_schema()),
        },
    }


def tools() -> list[dict]:
    return [WEB_SEARCH_TOOL, _submit_tool_spec()]


def _assistant_msg(message: Any) -> dict:
    return {
        "role": "assistant",
        "content": message.content or "",
        "tool_calls": [
            {
                "id": tc.id,
                "type": "function",
                "function": {"name": tc.function.name, "arguments": tc.function.arguments},
            }
            for tc in (message.tool_calls or [])
        ],
    }


def _resolve(
    batch: CandidateBatch, excluded: frozenset[str]
) -> tuple[list[ExposureCandidate], int, int]:
    """Cite-or-drop + exclusion + band sanity: a candidate survives only with
    http(s) citations for BOTH the cap and the segment, non-empty quotes, a
    ticker off the excluded list, and a cap inside the band (small tolerance —
    the refutation pass re-checks the exact figure)."""
    kept: list[ExposureCandidate] = []
    uncited = excluded_n = 0
    for c in batch.candidates[: MAX_CANDIDATES * 2]:  # hard bound even on a chatty model
        tick = c.ticker.strip().upper()
        if tick in excluded:
            excluded_n += 1
            logger.info("exposure: excluded ticker %s dropped", tick)
            continue
        urls_ok = all(
            (u or "").lower().startswith(("http://", "https://"))
            for u in (c.cap_source_url, c.segment_source_url)
        )
        if not urls_ok or not c.quotes or not (2.0 * 0.75 <= c.market_cap_usd_bn <= 100 * 1.1):
            uncited += 1
            logger.info("exposure: uncited/out-of-band candidate %s dropped", tick)
            continue
        kept.append(c)
        if len(kept) >= MAX_CANDIDATES:
            break
    return kept, uncited, excluded_n


def _payload_text(p: FamilyPayload, excluded: frozenset[str]) -> str:
    claims = "\n".join(f"  - \"{q}\"" for q in p.claims) or "  (no grounded claims available)"
    return (
        f"FAMILY: {p.name}\n"
        f"VALUE ACCRUES TO: {p.value_accrues}\n"
        f"DEMAND DIRECTION: {p.direction}\n"
        f"MECHANISM: {p.thesis}\n"
        f"PIPELINE EVIDENCE (grounded claim quotes from tracked research):\n{claims}\n"
        f"ADOPTION READ: {p.adoption_note}\n"
        f"EXCLUDED TICKERS (already tracked): {', '.join(sorted(excluded))}\n\n"
        "Research candidates per the rubric, then call submit_candidates."
    )


def discover_exposures(
    caller: LLMCaller,
    payload: FamilyPayload,
    excluded: frozenset[str],
    model: str,
    max_turns: int = MAX_TURNS,
) -> DiscoveryResult:
    """The bounded cited discovery loop for ONE family."""
    from frontier_intel.llm.budget import BudgetExceededError

    messages: list[dict[str, Any]] = [
        {"role": "system", "content": SYSTEM_PROMPT.format(max_candidates=MAX_CANDIDATES)},
        {"role": "user", "content": _payload_text(payload, excluded)},
    ]
    total = 0.0
    for turn in range(1, max_turns + 1):
        try:
            resp, _run_id, cost = caller.complete_turn(
                task=TASK, subject_id=payload.key, model=model, messages=messages, tools=tools()
            )
        except BudgetExceededError:
            logger.error("exposure %s: budget ceiling hit at turn %d", payload.key, turn)
            return DiscoveryResult(payload.key, "budget", (), 0, 0, None, turn - 1, total)
        total += cost
        if resp is None:
            return DiscoveryResult(payload.key, "error", (), 0, 0, None, turn, total)

        message = resp.choices[0].message
        tool_calls = message.tool_calls or []
        if not tool_calls:
            messages.append({"role": "assistant", "content": message.content or ""})
            messages.append(
                {
                    "role": "user",
                    "content": "Call submit_candidates now (empty list + none_found_reason "
                    "is fine). Every candidate needs its citations.",
                }
            )
            continue

        messages.append(_assistant_msg(message))
        for tc in tool_calls:
            if tc.function.name == SUBMIT_TOOL_NAME:
                try:
                    batch = CandidateBatch.model_validate(json.loads(tc.function.arguments or "{}"))
                except Exception as exc:  # noqa: BLE001 — malformed submission ends the loop
                    logger.error("exposure %s: invalid submission: %s", payload.key, exc)
                    return DiscoveryResult(payload.key, "error", (), 0, 0, None, turn, total)
                kept, uncited, excl = _resolve(batch, excluded)
                status = "ok" if kept else "none_found"
                return DiscoveryResult(
                    payload.key, status, tuple(kept), uncited, excl,
                    batch.none_found_reason, turn, total,
                )
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": json.dumps({"error": f"unknown tool {tc.function.name}"}),
                }
            )

    logger.warning("exposure %s: hit turn cap without submitting", payload.key)
    return DiscoveryResult(payload.key, "no_submit", (), 0, 0, None, max_turns, total)


# --- grounded DISCOVERY (Gemini; single turn, JSON-in-text) ---------------------
# Plan B after Anthropic's server-side web_search errored on invocation across
# three live runs (org-level; the one success was the anomaly): Gemini's search
# grounding is 9-for-9 on our ledger, so discovery moves there — one grounded
# turn, no function tools (grounding can't mix with them), CandidateBatch as
# JSON-in-text. Verification then becomes CLIENT-SIDE citation corroboration
# (below): we fetch the cited pages ourselves and check the quotes appear —
# machine-verifiable beats LLM-says-so, and it costs nothing.

_GROUNDED_FORMAT = """\
Reply with ONLY a JSON object (no prose before or after) shaped exactly:
{"candidates": [{"ticker": "...", "company": "...", "exchange": "...",
  "market_cap_usd_bn": 12.3, "cap_as_of": "YYYY-MM", "cap_source_url": "https://...",
  "exposed_segment": "...", "segment_source_url": "https://...",
  "thesis": "one sentence", "quotes": ["short verbatim span from a source"],
  "source_urls": ["https://...", "https://...", "https://..."]}],
 "none_found_reason": null}
Put >= 3 independent sources in source_urls, preferring machine-fetchable primary
docs (SEC/EDGAR, press releases, reputable news) over JS-rendered IR/market-cap pages.
"""


def _parse_batch_text(content: str | None) -> CandidateBatch | None:
    """CandidateBatch from a grounded text reply (fenced or bare JSON object)."""
    if not content:
        return None
    candidates = [m.group(1) for m in _JSON_FENCE_RE.finditer(content)]
    stripped = content.strip()
    if stripped.startswith("{"):
        candidates.append(stripped)
    i, j = content.find("{"), content.rfind("}")
    if 0 <= i < j:
        candidates.append(content[i : j + 1])
    for cand in candidates:
        try:
            return CandidateBatch.model_validate_json(cand)
        except Exception:  # noqa: BLE001 — try the next candidate shape
            continue
    return None


def discover_exposures_grounded(
    caller: LLMCaller,
    payload: FamilyPayload,
    excluded: frozenset[str],
    model: str,
) -> DiscoveryResult:
    """ONE Gemini-grounded discovery turn; same rubric, same _resolve gate."""
    from frontier_intel.llm.budget import BudgetExceededError

    messages: list[dict[str, Any]] = [
        {"role": "system", "content": SYSTEM_PROMPT.format(max_candidates=MAX_CANDIDATES)},
        {
            "role": "user",
            "content": _payload_text(payload, excluded).replace(
                "Research candidates per the rubric, then call submit_candidates.",
                "Research candidates per the rubric using your search grounding.\n\n"
                + _GROUNDED_FORMAT,
            ),
        },
    ]
    try:
        resp, _run_id, cost = caller.complete_turn(
            task=TASK,
            subject_id=f"{payload.key}:grounded",
            model=model,
            messages=messages,
            tools=[GEMINI_SEARCH_TOOL],
            # Grounded replies carry search context + up to 4 full scorecards;
            # the 2048 default truncates mid-JSON (observed finish_reason=length).
            max_tokens=8192,
        )
    except BudgetExceededError:
        return DiscoveryResult(payload.key, "budget", (), 0, 0, None, 0, 0.0)
    if resp is None:
        return DiscoveryResult(payload.key, "error", (), 0, 0, None, 1, 0.0)
    batch = _parse_batch_text(resp.choices[0].message.content)
    if batch is None:
        logger.warning("exposure %s: unparseable grounded discovery reply", payload.key)
        return DiscoveryResult(payload.key, "error", (), 0, 0, None, 1, cost)
    kept, uncited, excl = _resolve(batch, excluded)
    status = "ok" if kept else "none_found"
    return DiscoveryResult(
        payload.key, status, tuple(kept), uncited, excl, batch.none_found_reason, 1, cost
    )


def corroborate_candidate(fetch_page, cand: ExposureCandidate) -> dict[str, dict[str, bool]]:
    """CLIENT-SIDE citation check (no LLM, no cost): fetch each cited URL and
    verify (a) the page exists, (b) it mentions the company or ticker, and
    (c) at least one claimed quote appears (accent/whitespace-folded). The model
    cannot satisfy this by inventing URLs — the pages must really carry the
    claims. Deliberately weak-but-out-of-band, same doctrine as the moves
    corroboration gate; the human promotion step remains the backstop."""
    from frontier_intel.moves.agent import _flat

    out: dict[str, dict[str, bool]] = {}
    # ALL cited sources (cap + segment + the source_urls list), deduped — so a
    # single blocked IR/JS page can't decide the verdict; a quorum of fetchable
    # sources (corroboration_ok) carries it.
    cited = [cand.cap_source_url, cand.segment_source_url, *cand.source_urls]
    for url in dict.fromkeys(u for u in cited if u):
        page = fetch_page(url)
        if not page:
            out[url] = {"fetched": False, "names_company": False, "quote_found": False}
            continue
        flat = _flat(page)
        out[url] = {
            "fetched": True,
            "names_company": _flat(cand.company) in flat or _flat(cand.ticker) in flat,
            "quote_found": any(_flat(q) in flat for q in cand.quotes if len(q) >= 12),
        }
    return out


CORROBORATION_QUORUM = 2  # >= this many cited pages must load AND name the company


def corroboration_ok(cor: dict[str, dict[str, bool]]) -> bool:
    """THE 'citations check out' rule (one definition, shared by the runner's
    print + markdown paths): a QUORUM of the candidate's cited pages both load
    and name the company. Robust to one blocked IR/JS page — the old all()
    rule failed an otherwise well-sourced name on a single unfetchable URL."""
    confirmed = sum(1 for v in cor.values() if v["fetched"] and v["names_company"])
    return confirmed >= CORROBORATION_QUORUM


# --- cross-vendor refutation (Gemini grounding; single turn, JSON-in-text) ------

GEMINI_SEARCH_TOOL: dict[str, Any] = {"googleSearch": {}}
_JSON_FENCE_RE = re.compile(r"```(?:json)?\s*([\[{].*?[\]}])\s*```", re.DOTALL)

REFUTE_SYSTEM_PROMPT = """\
You are an adversarial fact-checker for an equity fund. Given ONE candidate
company and the rubric criteria it claims to meet, use web search to try to
REFUTE each criterion. Default to 'unverifiable' when you cannot find clear
evidence either way; 'refuted' requires citable contrary evidence.
"""


def _parse_refutation(content: str | None, ticker: str) -> RefutationVerdict | None:
    """RefutationVerdict from a grounded text reply. Array-tolerant (review
    finding): the moves parser's first-{/last-} heuristic breaks on a bare list
    of per-criterion objects, so a top-level [...] is wrapped into the schema's
    object form before validation."""
    if not content:
        return None
    candidates: list[str] = [m.group(1) for m in _JSON_FENCE_RE.finditer(content)]
    stripped = content.strip()
    if stripped[:1] in "[{":
        candidates.append(stripped)
    i, j = content.find("{"), content.rfind("}")
    if 0 <= i < j:
        candidates.append(content[i : j + 1])
    i, j = content.find("["), content.rfind("]")
    if 0 <= i < j:
        candidates.append(content[i : j + 1])
    for cand in candidates:
        if cand.lstrip().startswith("["):  # bare criteria array -> wrap
            cand = json.dumps({"ticker": ticker, "criteria": json.loads(cand)}) \
                if _loads_ok(cand) else cand
        try:
            return RefutationVerdict.model_validate_json(cand)
        except Exception:  # noqa: BLE001 — try the next candidate shape
            continue
    return None


def _loads_ok(text: str) -> bool:
    try:
        json.loads(text)
        return True
    except ValueError:
        return False


def refute_candidate(
    caller: LLMCaller, cand: ExposureCandidate, model: str
) -> RefutationVerdict | None:
    """One grounded Gemini turn attempting to refute every rubric criterion."""
    from frontier_intel.llm.budget import BudgetExceededError

    messages: list[dict[str, Any]] = [
        {"role": "system", "content": REFUTE_SYSTEM_PROMPT},
        {
            "role": "user",
            "content": (
                f"Candidate: {cand.company} ({cand.ticker}, {cand.exchange})\n"
                f"Claimed cap: ${cand.market_cap_usd_bn}bn as of {cand.cap_as_of} "
                f"({cand.cap_source_url})\n"
                f"Claimed exposed segment: {cand.exposed_segment} ({cand.segment_source_url})\n"
                f"Claimed thesis: {cand.thesis}\n\n"
                "Check these criteria: listed (real ticker, major exchange); cap_band "
                "($2-100bn at a recent date); segment (the named segment/product exists "
                "and is a real revenue line); direction (exposure matches the thesis "
                "direction); sources (the cited URLs are plausible primary-ish sources).\n"
                "Search the web, then reply with ONLY a JSON object:\n"
                '{"ticker": "' + cand.ticker + '", "criteria": ['
                '{"criterion": "listed|cap_band|segment|direction|sources", '
                '"verdict": "upheld|refuted|unverifiable", '
                '"evidence_url": "https://... or null", "note": "one line"}, ...]}'
            ),
        },
    ]
    try:
        resp, _run_id, _cost = caller.complete_turn(
            task=VERIFY_TASK,
            subject_id=f"exposure:{cand.ticker}",
            model=model,
            messages=messages,
            tools=[GEMINI_SEARCH_TOOL],
        )
    except BudgetExceededError:
        logger.error("exposure refute %s: budget ceiling hit", cand.ticker)
        return None
    if resp is None:
        return None
    v = _parse_refutation(resp.choices[0].message.content, cand.ticker)
    if v is None:
        logger.warning("exposure refute %s: unparseable grounded reply", cand.ticker)
    return v


# --- COMPARE stage: given a confirmed candidate, its listed rivals + the edge ----
# The discover->compare extension of the same lineage. A candidate is a name; the
# question an analyst asks next is "who else plays here, and why this one?". This
# runs ONE Gemini-grounded turn per candidate (same reliable search path as
# discovery), returns a CompetitiveComparison as JSON-in-text, and drops any rival
# or edge claim that isn't cited. It NEVER decides to buy — it stages the
# competitive map for the human, exactly like discovery stages candidates.

COMPARE_TASK = "exposure_compare"

COMPARE_SYSTEM_PROMPT = """\
You map the competitive landscape for a technology equity fund. Given ONE public
company and the specific revenue segment that exposes it to an AI-infrastructure
mechanism, do two things using web search only (NEVER from memory):

1. RIVALS: identify the main LISTED competitors in THAT segment (not the whole
   company — the named segment). For each: name, ticker if public, one line on
   how it competes there, and a source that names it as a rival in the segment.
2. EDGE: state, in one or two sentences, what puts the given company AHEAD of
   those rivals in this segment — grounded in citable evidence (a design win,
   a growth rate, a share statistic, a named product advantage). If it does NOT
   clearly lead, say so honestly — a truthful "no clear edge" is a valid answer.

Rules:
- Every rival and the edge must be backed by a source URL. Drop anything you
  cannot cite.
- Prefer a few well-sourced rivals over a long unsourced list.
- If you cannot find listed rivals or a citable edge, return empty lists and a
  none_found_reason.
"""

_COMPARE_FORMAT = """\
Reply with ONLY a JSON object (no prose before or after) shaped exactly:
{"ticker": "...", "segment": "...",
 "competitors": [{"name": "...", "ticker": "... or null",
   "competes_on": "...", "source_url": "https://..."}],
 "edge": "one or two sentences", "edge_source_url": "https://... or null",
 "edge_quotes": ["short verbatim span"], "none_found_reason": null}
"""


def _parse_comparison(content: str | None) -> CompetitiveComparison | None:
    """CompetitiveComparison from a grounded text reply (fenced or bare object)."""
    if not content:
        return None
    candidates = [m.group(1) for m in _JSON_FENCE_RE.finditer(content)]
    stripped = content.strip()
    if stripped.startswith("{"):
        candidates.append(stripped)
    i, j = content.find("{"), content.rfind("}")
    if 0 <= i < j:
        candidates.append(content[i : j + 1])
    for cand in candidates:
        try:
            return CompetitiveComparison.model_validate_json(cand)
        except Exception:  # noqa: BLE001 — try the next candidate shape
            continue
    return None


def _resolve_comparison(cmp: CompetitiveComparison) -> CompetitiveComparison:
    """Cite-or-drop for the compare stage: a rival survives only with an http(s)
    source; the edge is blanked unless it carries an http(s) source. Returns a
    cleaned copy — never invents, only removes the uncited."""
    kept = [
        c
        for c in cmp.competitors
        if (c.source_url or "").lower().startswith(("http://", "https://"))
    ]
    edge_ok = (cmp.edge_source_url or "").lower().startswith(("http://", "https://"))
    return cmp.model_copy(
        update={
            "competitors": kept,
            "edge": cmp.edge if edge_ok else "",
            "edge_source_url": cmp.edge_source_url if edge_ok else None,
            "edge_quotes": cmp.edge_quotes if edge_ok else [],
        }
    )


def compare_candidate_grounded(
    caller: LLMCaller, cand: ExposureCandidate, model: str
) -> CompetitiveComparison | None:
    """ONE Gemini-grounded turn: the candidate's listed rivals + the cited edge.
    Cite-or-drop applied to the result. Returns None on budget/parse failure
    (an honest miss, never a fabricated landscape)."""
    from frontier_intel.llm.budget import BudgetExceededError

    messages: list[dict[str, Any]] = [
        {"role": "system", "content": COMPARE_SYSTEM_PROMPT},
        {
            "role": "user",
            "content": (
                f"Company: {cand.company} ({cand.ticker}, {cand.exchange})\n"
                f"Exposed segment: {cand.exposed_segment}\n"
                f"Why it matters: {cand.thesis}\n\n"
                "Map its listed rivals in that segment and the cited edge, using your "
                "search grounding.\n\n" + _COMPARE_FORMAT
            ),
        },
    ]
    try:
        resp, _run_id, _cost = caller.complete_turn(
            task=COMPARE_TASK,
            subject_id=f"exposure:{cand.ticker}:compare",
            model=model,
            messages=messages,
            tools=[GEMINI_SEARCH_TOOL],
            max_tokens=8192,
        )
    except BudgetExceededError:
        logger.error("exposure compare %s: budget ceiling hit", cand.ticker)
        return None
    if resp is None:
        return None
    cmp = _parse_comparison(resp.choices[0].message.content)
    if cmp is None:
        logger.warning("exposure compare %s: unparseable grounded reply", cand.ticker)
        return None
    return _resolve_comparison(cmp)
