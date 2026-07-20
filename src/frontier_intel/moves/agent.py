"""The moves agent: a bounded, CITED web-search loop — one verdict per person.

Why this lane exists: the free move signal (``registry.moves`` over OpenAlex
affiliation histories) structurally cannot see founder-exits to non-indexed
companies (SSI, Thinking Machines, Core Automation) or moves into labs OpenAlex
doesn't index (Anthropic). Those are exactly the highest-value, most actionable
moves. This agent fills that gap with a small LLM spend.

Discipline (mirrors ``dossier.agent``):
  * every turn goes through ``LLMCaller.complete_turn`` — budget gate + itemized
    ledger row, so the spend of an N-person sweep is fully attributable;
  * the model reads the world only through the server-side ``web_search`` tool;
  * a claimed move is DROPPED unless it carries an http(s) ``source_url`` — the
    "never from memory" guarantee lives in ``_resolve``, not in trust;
  * ``moved=false`` is a valid terminal answer, so the loop is bounded and cheap.

Live liveness is a caller concern (``make_live_caller`` + ``--live``), never
inferred here; tests inject a scripted completion_fn exactly as the dossier
tests do.
"""

from __future__ import annotations

import json
import logging
import re
import unicodedata
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from frontier_intel.llm.client import LLMCaller
from frontier_intel.llm.sanitize import sanitize_schema
from frontier_intel.moves.schemas import AgentMove
from frontier_intel.registry.leads import load_leads, record_lead, set_status

logger = logging.getLogger(__name__)

PROMPT_VERSION = "v1"
TASK = "moves"
MAX_TURNS = 4
SUBMIT_TOOL_NAME = "submit_move"

# Anthropic server-side web search. The type string tracks the current models
# (Opus 4.8); it is passed straight through complete_turn -> litellm, and the
# search executes on Anthropic's side (no client handler). If a litellm/provider
# build rejects the tool, that surfaces on the FIRST live turn as an API error
# row — the spike gate — and the pure loop + tests below never depend on it.
WEB_SEARCH_TOOL: dict[str, Any] = {
    "type": "web_search_20260209",
    "name": "web_search",
    "max_uses": 4,
}

SYSTEM_PROMPT = """\
You track the career moves of researchers at frontier AI labs for a technology \
equity fund. For ONE named person, determine whether they have RECENTLY (roughly \
the last ~18 months) changed labs or founded/joined a company.

Rules:
- Use the web_search tool to check. NEVER answer from memory or prior knowledge.
- A move counts only if you can cite a specific source URL (news story, the \
person's own post, a company/lab announcement). No source -> moved=false.
- When done, call submit_move EXACTLY ONCE:
  * if you found a sourced move: moved=true with from_lab (if known), to, an \
approximate ISO date (e.g. 2025-07), source_url, confidence, and a one-line note;
  * otherwise: moved=false (this is a perfectly good answer — most people have \
not moved recently).
- Do not keep searching once you can answer. Do not name tickers."""


@dataclass(frozen=True)
class CitedMove:
    """A move that survived resolution: it has a destination and an http source."""

    person: str
    from_lab: str | None
    to: str
    date: str | None
    source_url: str
    confidence: str
    note: str | None


@dataclass
class PersonVerdict:
    person: str
    # moved | no_move | uncited | no_submit | error | budget
    status: str
    move: CitedMove | None
    turns: int
    cost_usd: float


@dataclass
class MovesAgentResult:
    verdicts: list[PersonVerdict]

    @property
    def moves(self) -> list[CitedMove]:
        return [v.move for v in self.verdicts if v.move is not None]

    @property
    def cost_usd(self) -> float:
        return sum(v.cost_usd for v in self.verdicts)


def _submit_tool_spec() -> dict:
    return {
        "type": "function",
        "function": {
            "name": SUBMIT_TOOL_NAME,
            "description": "Submit the move verdict for this person. Call EXACTLY once. "
            "moved=true requires a destination and a source_url; else moved=false.",
            "parameters": sanitize_schema(AgentMove.model_json_schema()),
        },
    }


def tools() -> list[dict]:
    """Server-side web_search + the terminal submit tool. web_search runs on
    Anthropic's side, so the only client-executed call is submit_move."""
    return [WEB_SEARCH_TOOL, _submit_tool_spec()]


def _assistant_msg(message: Any) -> dict:
    """Rebuild the assistant turn (with tool_calls) for the next request."""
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


def _resolve(person: str, sub: AgentMove, turn: int, cost: float) -> PersonVerdict:
    """The cite-or-drop gate: a claimed move survives only with a destination and
    an http(s) source. Everything else is a clean non-move verdict."""
    if not sub.moved:
        return PersonVerdict(person, "no_move", None, turn, cost)
    url = (sub.source_url or "").strip()
    if not url.lower().startswith(("http://", "https://")) or not (sub.to or "").strip():
        # Model asserted a move but couldn't cite it (or named no destination) —
        # exactly the memory-guess this lane must refuse.
        logger.info("moves %s: uncited move claim dropped", person)
        return PersonVerdict(person, "uncited", None, turn, cost)
    return PersonVerdict(
        person,
        "moved",
        CitedMove(person, sub.from_lab, sub.to.strip(), sub.date, url, sub.confidence, sub.note),
        turn,
        cost,
    )


def _run_one(caller: LLMCaller, person: str, model: str, max_turns: int) -> PersonVerdict:
    from frontier_intel.llm.budget import BudgetExceededError

    messages: list[dict[str, Any]] = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": f"Has {person} recently changed labs or founded/joined a company? "
            "Search the web, then call submit_move.",
        },
    ]
    total = 0.0
    for turn in range(1, max_turns + 1):
        try:
            resp, _run_id, cost = caller.complete_turn(
                task=TASK, subject_id=person, model=model, messages=messages, tools=tools()
            )
        except BudgetExceededError:
            logger.error("moves %s: budget ceiling hit at turn %d", person, turn)
            return PersonVerdict(person, "budget", None, turn - 1, total)
        total += cost
        if resp is None:  # error/truncation already recorded on the ledger row
            return PersonVerdict(person, "error", None, turn, total)

        message = resp.choices[0].message
        tool_calls = message.tool_calls or []
        if not tool_calls:
            # Bare text turn: nudge once toward a decision, then give up.
            messages.append({"role": "assistant", "content": message.content or ""})
            messages.append(
                {
                    "role": "user",
                    "content": "Call submit_move with your finding (moved=false if none). "
                    "Cite a source_url for any move.",
                }
            )
            continue

        messages.append(_assistant_msg(message))
        for tc in tool_calls:
            if tc.function.name == SUBMIT_TOOL_NAME:
                try:
                    sub = AgentMove.model_validate(json.loads(tc.function.arguments or "{}"))
                except Exception as exc:  # malformed submission — record and stop
                    logger.error("moves %s: invalid submission: %s", person, exc)
                    return PersonVerdict(person, "error", None, turn, total)
                return _resolve(person, sub, turn, total)
            # web_search is server-side and should never surface as a client call;
            # if some other/unknown tool call appears, hand back an error result
            # and let the bounded loop continue rather than crash the sweep.
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": json.dumps({"error": f"unknown tool {tc.function.name}"}),
                }
            )

    logger.warning("moves %s: hit turn cap without submitting", person)
    return PersonVerdict(person, "no_submit", None, max_turns, total)


def run_moves_agent(
    caller: LLMCaller,
    *,
    people: list[str],
    model: str,
    max_turns: int = MAX_TURNS,
    conn=None,
    fetch_page=None,
) -> MovesAgentResult:
    """DISCOVERY mode: the bounded cited loop once per person. Sequential (the
    budget gate is not concurrency-safe) and ordered, so a mid-sweep budget stop
    leaves a clean prefix of verdicts. With `conn`, each cited move is also
    staged in move_leads AND marked confirmed — an agent-discovered move is born
    verified (it exists only because a web search just cited it)."""
    verdicts = []
    fetch_page = fetch_page or _default_fetch
    for p in people:
        v = _run_one(caller, p, model, max_turns)
        verdicts.append(v)
        if v.status == "budget":
            # the gate raised BEFORE any spend for this person — stop instead of
            # grinding through the rest of the queue raising the same error
            break
        if conn is not None and v.move is not None:
            now = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
            lead_id = record_lead(
                conn,
                source="agent",
                person=v.move.person,
                to_org=v.move.to,
                from_org=v.move.from_lab,
                when_hint=v.move.date,
                evidence_url=v.move.source_url,
                evidence_quote=v.move.note,
                now=now,
            )
            # CITE-AND-CORROBORATE, not cite-or-drop alone: the model can emit a
            # plausible URL it never read. Confirm only when (a) the cited page
            # actually FETCHES and MENTIONS the person, and (b) the lead is still
            # unverified (a re-run must never resurrect a rejected lead — review).
            row = conn.execute("SELECT status FROM move_leads WHERE id=?", (lead_id,)).fetchone()
            if row["status"] == "unverified" and _corroborate(
                fetch_page, v.move.source_url, v.move.person
            ):
                set_status(conn, lead_id, "confirmed", evidence_url=v.move.source_url)
            else:
                logger.warning(
                    "moves %s: cited move staged UNVERIFIED (corroboration failed "
                    "or lead already terminal)",
                    v.move.person,
                )
            conn.commit()
    return MovesAgentResult(verdicts)


# --- corroboration: the out-of-band check behind every status flip -----------

_NON_ALNUM = re.compile(r"[^a-z0-9]+")


def _flat(text: str) -> str:
    """Lowercase + FOLD ACCENTS (NFD, drop combining marks) + collapse non-alnum.
    The accent fold is load-bearing: the live Rozière control failed because the
    cited article spells 'Rozière' while the lead says 'roziere' — without
    folding, 'è' became a space and the name check missed. (Same bug class as
    the podcast matcher fix — keep these two flatteners in agreement.)"""
    text = unicodedata.normalize("NFD", text.lower())
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    return " " + _NON_ALNUM.sub(" ", text).strip() + " "


def _default_fetch(url: str) -> str | None:
    """Fetch the cited page (real network — only ever reached on live runs; tests
    inject a fake). Browser-shaped headers: news sites 403 plain HTTP clients
    (live finding — a correct citation was downgraded because OUR fetch was
    blocked, not because the citation was bad). None on any error: an
    unfetchable citation still corroborates nothing (precision-first; the lead
    stays queued for a human)."""
    import httpx

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/126.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.8",
        # Sec-Fetch: ai.meta.com 400s without these (measured in the A/B run —
        # the same lesson the blog lane learned); harmless elsewhere
        "Sec-Fetch-Mode": "navigate",
        "Sec-Fetch-Dest": "document",
        "Sec-Fetch-Site": "none",
        "Upgrade-Insecure-Requests": "1",
    }
    try:
        resp = httpx.get(url, follow_redirects=True, timeout=15.0, headers=headers)
        if resp.status_code >= 400:
            logger.warning("corroboration fetch HTTP %d for %s", resp.status_code, url)
            return None
        return resp.text
    except httpx.HTTPError as exc:
        logger.warning("corroboration fetch failed for %s: %s", url, exc)
        return None


def _corroborate(fetch_page, url: str, person: str) -> bool:
    """Does the cited page actually mention the person? A deliberately WEAK but
    OUT-OF-BAND check: the model cannot satisfy it by inventing a URL (the page
    must exist and be about the person). It does NOT prove the move itself —
    that residual risk (an SEO'd page about the person) is documented, and the
    human queue remains the backstop."""
    page = fetch_page(url)
    if not page:
        return False
    return _flat(person) in _flat(page)


# --- VERIFICATION mode: the move_leads queue ---------------------------------

SUBMIT_VERDICT_TOOL_NAME = "submit_verdict"

VERIFY_SYSTEM_PROMPT = """\
You verify ONE staged claim that a named AI researcher moved to an organization.
You are given the claim (person, destination, maybe origin/date) and its staged
evidence. Rules:
- Use the web_search tool to check the claim against the public record. NEVER
  decide from memory.
- verdict 'confirmed' ONLY with a source_url that states the move happened;
  'refuted' ONLY with a source_url that contradicts it (e.g. the person is
  clearly still at the origin, or the claim confuses two people);
- otherwise 'unsupported' — the claim simply stays in the queue. This is a
  perfectly good answer; do not stretch weak evidence into a verdict.
- Mind namesakes: the claim may come from a name collision. If the sources you
  find are about a DIFFERENT person with the same name, that supports 'refuted'
  (say so in the note) or 'unsupported' if unclear.
- When done, call submit_verdict EXACTLY ONCE."""


@dataclass
class LeadOutcome:
    lead_id: int
    person: str
    to_org: str
    verdict: str  # confirmed | rejected | unsupported | error | budget | no_submit
    source_url: str | None
    date: str | None
    turns: int
    cost_usd: float


def _verdict_tool_spec() -> dict:
    from frontier_intel.moves.schemas import LeadVerdict

    return {
        "type": "function",
        "function": {
            "name": SUBMIT_VERDICT_TOOL_NAME,
            "description": "Submit the verdict for this ONE claim. Call EXACTLY once. "
            "confirmed/refuted require a source_url; otherwise use unsupported.",
            "parameters": sanitize_schema(LeadVerdict.model_json_schema()),
        },
    }


def verify_tools() -> list[dict]:
    return [WEB_SEARCH_TOOL, _verdict_tool_spec()]


# Gemini's search grounding (google_search) historically cannot be mixed with
# function tools in one request, so the Gemini arm is a SINGLE grounded turn
# constrained to JSON-in-text, validated client-side against the same LeadVerdict
# schema. The downstream corroboration gate is provider-agnostic — it does not
# care which model answered.
GEMINI_SEARCH_TOOL: dict[str, Any] = {"googleSearch": {}}
_JSON_FENCE_RE = re.compile(r"```(?:json)?\s*(\{.*?\})\s*```", re.DOTALL)


def _parse_verdict_text(content: str | None):
    """LeadVerdict from a grounded text reply: fenced JSON, bare JSON, or the
    first {...} block. None if nothing validates."""
    from frontier_intel.moves.schemas import LeadVerdict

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
            return LeadVerdict.model_validate_json(cand)
        except Exception:  # noqa: BLE001 — try the next candidate shape
            continue
    return None


def _verify_one_grounded(caller: LLMCaller, lead: dict, model: str) -> LeadOutcome:
    """One grounded turn (Gemini): search grounding + JSON-in-text verdict."""
    from frontier_intel.llm.budget import BudgetExceededError

    claim = f"{lead['person']} moved to {lead['to_org']}"
    if lead.get("from_org"):
        claim += f" (from {lead['from_org']})"
    staged = lead.get("evidence_quote") or "(no staged quote)"
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": VERIFY_SYSTEM_PROMPT},
        {
            "role": "user",
            "content": (
                f"Claim: {claim}\nStaged evidence ({lead['source']} lane): {staged}\n\n"
                "Search the web, then reply with ONLY a JSON object (no prose, no "
                "markdown fence needed):\n"
                '{"verdict": "confirmed|refuted|unsupported", '
                '"source_url": "https://... or null", '
                '"date": "YYYY-MM or null", "note": "one line"}'
            ),
        },
    ]
    try:
        resp, _run_id, cost = caller.complete_turn(
            task="moves_verify",
            subject_id=f"lead:{lead['id']}",
            model=model,
            messages=messages,
            tools=[GEMINI_SEARCH_TOOL],
        )
    except BudgetExceededError:
        return LeadOutcome(lead["id"], lead["person"], lead["to_org"], "budget", None, None, 0, 0.0)
    if resp is None:
        return LeadOutcome(lead["id"], lead["person"], lead["to_org"], "error", None, None, 1, 0.0)
    v = _parse_verdict_text(resp.choices[0].message.content)
    if v is None:
        logger.warning("moves_verify lead:%s (%s): unparseable grounded reply", lead["id"], model)
        return LeadOutcome(lead["id"], lead["person"], lead["to_org"], "error", None, None, 1, cost)
    url = (v.source_url or "").strip()
    cited = url.lower().startswith(("http://", "https://"))
    if v.verdict in ("confirmed", "refuted") and not cited:
        return LeadOutcome(
            lead["id"], lead["person"], lead["to_org"], "unsupported", None, None, 1, cost
        )
    mapped = {"confirmed": "confirmed", "refuted": "rejected"}.get(v.verdict, "unsupported")
    return LeadOutcome(
        lead["id"], lead["person"], lead["to_org"], mapped, url if cited else None, v.date, 1, cost
    )


def _verify_one(caller: LLMCaller, lead: dict, model: str, max_turns: int) -> LeadOutcome:
    # provider dispatch: Anthropic runs the tool-loop; Gemini runs one grounded turn
    if model.startswith("gemini/"):
        return _verify_one_grounded(caller, lead, model)
    return _verify_one_anthropic(caller, lead, model, max_turns)


def _verify_one_anthropic(caller: LLMCaller, lead: dict, model: str, max_turns: int) -> LeadOutcome:
    from frontier_intel.llm.budget import BudgetExceededError
    from frontier_intel.moves.schemas import LeadVerdict

    claim = f"{lead['person']} moved to {lead['to_org']}"
    if lead.get("from_org"):
        claim += f" (from {lead['from_org']})"
    staged = lead.get("evidence_quote") or "(no staged quote)"
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": VERIFY_SYSTEM_PROMPT},
        {
            "role": "user",
            "content": f"Claim: {claim}\nStaged evidence ({lead['source']} lane): {staged}\n"
            "Search the web, then call submit_verdict.",
        },
    ]
    total = 0.0
    for turn in range(1, max_turns + 1):
        try:
            resp, _run_id, cost = caller.complete_turn(
                task="moves_verify",
                subject_id=f"lead:{lead['id']}",
                model=model,
                messages=messages,
                tools=verify_tools(),
            )
        except BudgetExceededError:
            return LeadOutcome(
                lead["id"], lead["person"], lead["to_org"], "budget", None, None, turn - 1, total
            )
        total += cost
        if resp is None:
            return LeadOutcome(
                lead["id"], lead["person"], lead["to_org"], "error", None, None, turn, total
            )
        message = resp.choices[0].message
        tool_calls = message.tool_calls or []
        if not tool_calls:
            messages.append({"role": "assistant", "content": message.content or ""})
            messages.append(
                {
                    "role": "user",
                    "content": "Call submit_verdict (unsupported is fine if unsure).",
                }
            )
            continue
        messages.append(_assistant_msg(message))
        for tc in tool_calls:
            if tc.function.name == SUBMIT_VERDICT_TOOL_NAME:
                try:
                    v = LeadVerdict.model_validate(json.loads(tc.function.arguments or "{}"))
                except Exception as exc:
                    logger.error("moves_verify lead:%s invalid submission: %s", lead["id"], exc)
                    return LeadOutcome(
                        lead["id"],
                        lead["person"],
                        lead["to_org"],
                        "error",
                        None,
                        None,
                        turn,
                        total,
                    )
                url = (v.source_url or "").strip()
                cited = url.lower().startswith(("http://", "https://"))
                # cite-or-drop for VERDICTS: an uncited confirm/refute is only
                # ever 'unsupported' — the lead stays in the queue
                if v.verdict in ("confirmed", "refuted") and not cited:
                    return LeadOutcome(
                        lead["id"],
                        lead["person"],
                        lead["to_org"],
                        "unsupported",
                        None,
                        None,
                        turn,
                        total,
                    )
                mapped = {"confirmed": "confirmed", "refuted": "rejected"}.get(
                    v.verdict, "unsupported"
                )
                return LeadOutcome(
                    lead["id"],
                    lead["person"],
                    lead["to_org"],
                    mapped,
                    url if cited else None,
                    v.date,
                    turn,
                    total,
                )
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": json.dumps({"error": f"unknown tool {tc.function.name}"}),
                }
            )
    return LeadOutcome(
        lead["id"], lead["person"], lead["to_org"], "no_submit", None, None, max_turns, total
    )


def run_lead_verification(
    conn,
    caller: LLMCaller,
    *,
    model: str,
    limit: int | None = None,
    max_turns: int = MAX_TURNS,
    fetch_page=None,
    lead_ids: list[int] | None = None,
    apply: bool = True,
) -> list[LeadOutcome]:
    """VERIFICATION mode: work the move_leads queue. confirmed -> status
    'confirmed' (+ deciding URL/date attached); refuted -> 'rejected';
    unsupported/error -> the lead stays unverified. Every status flip is
    CORROBORATED first (the deciding page must fetch and mention the person —
    an invented URL flips nothing); uncorroborated verdicts downgrade to
    unsupported. Flips commit per lead, so a budget stop preserves every paid
    verdict. NB evidence_url on a REJECTED lead is the CONTRADICTING source
    (evidence-against), by design. apply=False collects verdicts WITHOUT
    flipping status — the comparison-harness mode (A/B arms must see the same
    queue state and must not double-flip)."""
    fetch_page = fetch_page or _default_fetch
    queue = load_leads(conn, status="unverified")
    if lead_ids is not None:
        wanted = set(lead_ids)
        queue = [lead for lead in queue if lead["id"] in wanted]
    if limit is not None:
        queue = queue[:limit]
    outcomes: list[LeadOutcome] = []
    for lead in queue:
        outcome = _verify_one(caller, lead, model, max_turns)
        if outcome.verdict in ("confirmed", "rejected") and not _corroborate(
            fetch_page, outcome.source_url, outcome.person
        ):
            logger.warning(
                "moves_verify lead:%s verdict %s downgraded — cited page failed corroboration: %s",
                outcome.lead_id,
                outcome.verdict,
                outcome.source_url,
            )
            outcome.verdict = "unsupported"
            outcome.source_url = None
        outcomes.append(outcome)
        if apply and outcome.verdict in ("confirmed", "rejected"):
            set_status(
                conn,
                outcome.lead_id,
                outcome.verdict,
                evidence_url=outcome.source_url,
                when_hint=outcome.date,
            )
            conn.commit()
        if outcome.verdict == "budget":
            break
    return outcomes
