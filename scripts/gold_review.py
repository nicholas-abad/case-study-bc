"""Generate a read-only VERIFICATION-REVIEW page for the register gold set.

Renders eval/labels/register_gold.yaml as review cards with clickable sources,
status/confidence badges, and per-section progress. READ-ONLY by design: edits
still flow through the YAML + git (a pre-registration file should change
deliberately, not via a button). Re-run after editing the gold to refresh.

Usage: uv run python scripts/gold_review.py [out.html]
"""

from __future__ import annotations

import html
import sys
from pathlib import Path

import yaml

GOLD = Path("eval/labels/register_gold.yaml")


def esc(x) -> str:
    return html.escape(str(x)) if x is not None else ""


def link(url, text=None) -> str:
    if not url:
        return esc(text or "")
    return f'<a href="{esc(url)}" target="_blank" rel="noopener">{esc(text or url)}</a>'


def verified(e: dict) -> bool:
    return bool(e.get("manually_verified"))


def badge(text, cls) -> str:
    return f'<span class="b {cls}">{esc(text)}</span>'


def status_badge(e: dict) -> str:
    if verified(e):
        v = e["manually_verified"]
        return badge(f"verified{'' if v is True else ' · ' + str(v)}", "ok")
    return badge("needs review", "warn")


def conf_badge(e: dict) -> str:
    c = e.get("confidence")
    return badge(f"conf {c}", {"high": "ok", "med": "warn", "low": "crit"}.get(c, "mut")) if c else ""


def progress(items) -> str:
    total = len(items)
    done = sum(1 for i in items if verified(i))
    pct = round(100 * done / total) if total else 0
    return (
        f'<div class="prog"><div class="bar"><span style="width:{pct}%"></span></div>'
        f'<span class="pl">{done}/{total} verified</span></div>'
    )


def card(title_html: str, body_rows: list[str], right: str = "") -> str:
    rows = "".join(f'<div class="row">{r}</div>' for r in body_rows if r)
    return (
        f'<div class="card"><div class="chead"><div class="ct">{title_html}</div>'
        f'<div class="cr">{right}</div></div>{rows}</div>'
    )


def render(gold: dict) -> str:
    labs = gold.get("labs", [])
    rosters = gold.get("rosters", [])
    people = [p for p in gold.get("held_out_people", []) if p.get("name")]
    pairs = gold.get("er_pairs", [])
    moves = [m for m in gold.get("known_moves", []) if m.get("person")]

    # --- labs ---
    lab_cards = []
    for lab in labs:
        ch = lab.get("channels", {}) or {}
        chips = " · ".join(
            link(ch.get(k), k) for k in ("blog", "x", "github") if ch.get(k)
        )
        proxies = lab.get("public_proxies") or []
        if proxies:
            prows = []
            for p in proxies:
                s = {"direct": "ok", "strong": "ok", "med": "warn"}.get(p.get("strength"), "mut")
                prows.append(
                    f'<b>{esc(p.get("ticker"))}</b> {badge(p.get("strength"), s)} '
                    f'<span class="mut">{esc(p.get("via"))}</span> {link(p.get("source"), "source")}'
                )
            proxy_html = '<div class="sub">proxies: ' + " &nbsp;·&nbsp; ".join(prows) + "</div>"
        else:
            proxy_html = '<div class="sub mut">no public proxy — routes via value chain (deliberate)</div>'
        title = f'{esc(lab.get("name"))} {badge(lab.get("status"), "mut")}'
        lab_cards.append(card(title, [f"channels: {chips}", proxy_html], status_badge(lab)))

    # --- rosters ---
    ros_cards = []
    for r in rosters:
        aid = r.get("arxiv")
        title = link(f"https://arxiv.org/abs/{aid}", f"arXiv:{aid}") + f' {badge(r.get("lab"), "mut")}'
        ros_cards.append(
            card(title, ["<span class='mut'>check: arXiv id maps to the named report; full author list fetchable</span>"], status_badge(r))
        )

    # --- people ---
    ppl_cards = []
    for p in people:
        ids = p.get("identities", {}) or {}
        urls = p.get("urls", {}) or {}
        idbits = []
        for k in ("arxiv", "github", "x"):
            v = ids.get(k)
            if not v:
                continue
            idbits.append(f"{k}: " + (link(urls[k], v) if urls.get(k) else esc(v)))
        title = f'{esc(p.get("name"))} {badge(p.get("lab"), "mut")} {badge(p.get("role"), "mut")}'
        right = status_badge(p) + " " + conf_badge(p)
        ppl_cards.append(card(title, [" &nbsp;·&nbsp; ".join(idbits) or "<span class='mut'>arXiv name only</span>",
                                      "<span class='mut'>check: affiliation current; handle is theirs</span>"], right))

    # --- er pairs ---
    er_cards = []
    for pr in pairs:
        a, b = pr.get("a", {}), pr.get("b", {})
        atxt = f'{a.get("source")}:{link(a.get("url"), a.get("id")) if a.get("url") else esc(a.get("id"))}'
        btxt = f'{b.get("source")}:{link(b.get("url"), b.get("id")) if b.get("url") else esc(b.get("id"))}'
        same = pr.get("same")
        rel = badge("SAME" if same else "DIFFERENT", "ok" if same else "crit")
        rows = [f"{atxt} &nbsp;↔&nbsp; {btxt} &nbsp; {rel}"]
        if pr.get("note"):
            rows.append(f'<span class="mut">{esc(pr["note"])}</span>')
        er_cards.append(card("ER pair", rows, status_badge(pr) + " " + conf_badge(pr)))

    # --- moves ---
    mv_cards = []
    for m in moves:
        tcls = {"founder_exit": "warn", "lab_to_lab": "mut", "join": "mut"}.get(m.get("type"), "mut")
        title = f'{esc(m.get("person"))} {badge(m.get("type"), tcls)}'
        row = f'{esc(m.get("from_lab"))} &nbsp;→&nbsp; <b>{esc(m.get("to"))}</b> &nbsp;<span class="mut">{esc(m.get("date"))}</span>'
        if m.get("connecting_field"):
            row += f' {badge("connecting: " + str(m["connecting_field"]), "warn")}'
        mv_cards.append(card(title, [row], status_badge(m) + " " + conf_badge(m)))

    sections = [
        ("Labs", "reference config · channels + proxies", labs, lab_cards),
        ("Rosters", "roster_recall ground truth", rosters, ros_cards),
        ("Held-out people", "rediscovery_rate ground truth", people, ppl_cards),
        ("ER pairs", "entity-resolution P/R/F1", pairs, er_cards),
        ("Known moves", "moves_recall + latency", moves, mv_cards),
    ]
    all_items = labs + rosters + people + pairs + moves
    total, done = len(all_items), sum(1 for i in all_items if verified(i))

    body = []
    for name, sub, items, cards in sections:
        body.append(
            f'<section><div class="shead"><h2>{esc(name)} '
            f'<span class="scount">{len(items)}</span></h2>'
            f'<span class="ssub">{esc(sub)}</span>{progress(items)}</div>'
            + "".join(cards) + "</section>"
        )

    return TEMPLATE.replace("{{OVERALL}}", f"{done}/{total}").replace(
        "{{OVERALLPCT}}", str(round(100 * done / total) if total else 0)
    ).replace("{{BODY}}", "".join(body))


TEMPLATE = """<title>Gold set — verification review</title>
<style>
  :root{--bg:#F6F7F9;--surface:#FFFFFF;--ink:#16181D;--muted:#5B6472;--faint:#8A93A2;
    --hair:#E2E5EA;--accent:#2F6BFF;--ok:#148F5B;--warn:#B67A1E;--crit:#C7384A;
    --ok-bg:#E7F5EE;--warn-bg:#F8EFD9;--crit-bg:#FBEAEC;--mut-bg:#EDEFF3;
    --mono:ui-monospace,"SF Mono",Menlo,Consolas,monospace;--sans:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;}
  @media (prefers-color-scheme:dark){:root{--bg:#0D0F13;--surface:#14171C;--ink:#E7EAF0;--muted:#9AA3B2;
    --faint:#6B7484;--hair:#242A33;--accent:#5B8CFF;--ok:#35C08A;--warn:#E0A94A;--crit:#F26B7E;
    --ok-bg:#12251C;--warn-bg:#2A2213;--crit-bg:#2A1519;--mut-bg:#1B1F26;}}
  :root[data-theme="dark"]{--bg:#0D0F13;--surface:#14171C;--ink:#E7EAF0;--muted:#9AA3B2;--faint:#6B7484;
    --hair:#242A33;--accent:#5B8CFF;--ok:#35C08A;--warn:#E0A94A;--crit:#F26B7E;
    --ok-bg:#12251C;--warn-bg:#2A2213;--crit-bg:#2A1519;--mut-bg:#1B1F26;}
  :root[data-theme="light"]{--bg:#F6F7F9;--surface:#FFFFFF;--ink:#16181D;--muted:#5B6472;--faint:#8A93A2;
    --hair:#E2E5EA;--accent:#2F6BFF;--ok:#148F5B;--warn:#B67A1E;--crit:#C7384A;
    --ok-bg:#E7F5EE;--warn-bg:#F8EFD9;--crit-bg:#FBEAEC;--mut-bg:#EDEFF3;}
  *{box-sizing:border-box}
  body{margin:0;background:var(--bg);color:var(--ink);font-family:var(--sans);font-size:15px;line-height:1.55}
  main{max-width:840px;margin:0 auto;padding:clamp(24px,5vw,52px) clamp(16px,4vw,32px) 90px}
  .eyebrow{font-family:var(--mono);font-size:12px;letter-spacing:.15em;text-transform:uppercase;color:var(--accent);font-weight:600}
  h1{font-size:clamp(26px,5vw,36px);letter-spacing:-.02em;font-weight:800;margin:.4em 0 .2em}
  .dek{color:var(--muted);max-width:66ch;margin:0 0 18px}
  .overall{display:flex;align-items:center;gap:14px;background:var(--surface);border:1px solid var(--hair);
    border-radius:12px;padding:14px 18px;margin:18px 0 8px}
  .overall .big{font-family:var(--mono);font-size:20px;font-weight:600}
  .bar{flex:1;height:8px;background:var(--mut-bg);border-radius:99px;overflow:hidden;min-width:80px}
  .bar span{display:block;height:100%;background:var(--accent);border-radius:99px}
  section{margin-top:34px}
  .shead{border-bottom:1px solid var(--hair);padding-bottom:10px;margin-bottom:14px}
  .shead h2{font-size:19px;margin:0 0 2px;letter-spacing:-.01em}
  .scount{font-family:var(--mono);font-size:13px;color:var(--faint);font-weight:500}
  .ssub{font-family:var(--mono);font-size:11px;letter-spacing:.08em;text-transform:uppercase;color:var(--faint)}
  .prog{display:flex;align-items:center;gap:10px;margin-top:8px}
  .prog .pl{font-family:var(--mono);font-size:11px;color:var(--muted);white-space:nowrap}
  .card{background:var(--surface);border:1px solid var(--hair);border-radius:11px;padding:13px 15px;margin-bottom:9px}
  .chead{display:flex;justify-content:space-between;gap:12px;align-items:flex-start}
  .ct{font-weight:650;font-size:15px} .ct b{font-weight:650}
  .cr{flex:none;text-align:right;white-space:nowrap}
  .row{font-size:13.5px;color:var(--ink);margin-top:8px;line-height:1.5;word-break:break-word}
  .row b{font-family:var(--mono);font-weight:600}
  .sub{margin-top:8px;font-size:13px}
  .mut{color:var(--muted)}
  a{color:var(--accent);text-decoration:none} a:hover{text-decoration:underline}
  .b{font-family:var(--mono);font-size:10.5px;letter-spacing:.04em;padding:2px 7px;border-radius:6px;
    font-weight:600;white-space:nowrap;display:inline-block}
  .b.ok{background:var(--ok-bg);color:var(--ok)} .b.warn{background:var(--warn-bg);color:var(--warn)}
  .b.crit{background:var(--crit-bg);color:var(--crit)} .b.mut{background:var(--mut-bg);color:var(--muted)}
  .foot{margin-top:44px;padding-top:18px;border-top:1px solid var(--hair);font-family:var(--mono);
    font-size:11.5px;color:var(--faint);line-height:1.7}
</style>
<main>
  <span class="eyebrow">Register gold set · verification review</span>
  <h1>Curating the ground truth</h1>
  <p class="dek">Read-only review of every gold-set entry — claim, clickable sources, status. Verify in a
  source (opens in a new tab), then the decision is applied to the YAML and committed (a pre-registration
  file changes deliberately, not by a button). Re-generate to refresh after edits.</p>
  <div class="overall"><span class="big">{{OVERALL}}</span>
    <div class="bar"><span style="width:{{OVERALLPCT}}%"></span></div>
    <span class="mut">entries marked <code>manually_verified</code></span></div>
  {{BODY}}
  <div class="foot">Generated from eval/labels/register_gold.yaml · read-only snapshot ·
    green = verified, amber = needs review. Links open the source in a new tab (most sites block in-page embedding).</div>
</main>
"""


def main() -> None:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("gold_review.html")
    gold = yaml.safe_load(GOLD.read_text())
    out.write_text(render(gold), encoding="utf-8")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
