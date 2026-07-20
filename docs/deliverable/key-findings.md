# Key findings: companies the system surfaced, and what to do about them

_Frontier Lab Intelligence · the run's actionable output · 2026-07-20_

This is the page to read first. Starting only from its own evidence — which AI
techniques are heating up, and which models are actually being used — the system
pointed at a set of mid-sized public companies that stand to benefit. Below, each
one gets the same treatment: what it does, why the system flagged it, the
evidence, who it competes with, what puts it ahead (or not), and a plain call.

**Two honesty notes up front.** (1) The *company names* came from the pipeline
(a blind agent researching the open web from the pipeline's evidence; see
`architecture.md`). The *competitor and "why this one" analysis* is a layer added
on top by hand — researched and cited here, not produced by the pipeline — and
it is screening-grade: named rivals and a cited edge, not a full valuation model.
(2) The company market caps are the values the pipeline captured on 2026-07-19
and move with the market; treat them as "which size bucket," not live quotes.

## The short version

| Company | Ticker | ~Size | The AI link | Call |
|---|---|--:|---|---|
| Astera Labs | ALAB | ~$52bn | connectivity chips that keep AI chips talking | **verify, then hold** — highest conviction |
| Coherent | COHR | ~$54bn | the optics that move data between AI servers | **verify, then hold** |
| Fabrinet | FN | ~$17bn | the factory that builds those optics | **look into** — new name, one concentration risk |
| Credo | CRDO | ~$38bn | power-saving cables for AI racks | **look into** — new name, strong niche |
| Modine | MOD | ~$12bn | cooling for AI datacenters | **look into** — the mid-cap way to play cooling |
| Supermicro | SMCI | ~$16bn | AI servers | **pass** — the system re-found it; we don't like it |

ALAB, COHR, FN and MOD are now in the delivered investment report's
"mid/large-growth exposure" lines (`reports/investment.md`); CRDO is a staged
candidate awaiting review; SMCI was deliberately kept out of the promotion (it
still appears elsewhere in the report as xAI's public proxy, but is not a
promoted exposure name). That path — machine finds, human decides what gets
promoted — is the design, working.

---

## 1. Astera Labs (ALAB) — highest conviction

**What it does.** Makes the small connectivity chips (called retimers) that let
the many chips in an AI server talk to each other at full speed without the
signal degrading.

**Why the system flagged it.** Both the "more thinking at answer-time" and the
"mixture-of-experts" techniques point the same way: as AI models get split across
more and more chips, the traffic between those chips explodes, and something has
to carry it cleanly. The blind agent landed on Astera — and so had our analyst,
independently. That agreement is the strongest signal in the whole run.

**The evidence.** The agent cited Astera's rack-scale connectivity products and
its market cap in the target range. (The machine citation check came back weak
only because Astera's investor pages block automated readers, not because the
claim looks wrong.)

**Who else plays here.** Broadcom and Marvell (both far larger), plus Montage,
Parade, Microchip, Rambus — and Credo, below.

**The edge.** Astera ships the industry's first and only high-volume PCIe 6
retimers (its Aries 6 line) and runs gross margins around 68–72%, which signals
real pricing power against much bigger rivals — they lead on adjacent silicon,
but Astera leads on production-ready retimers ([SemiAnalysis](https://newsletter.semianalysis.com/p/astera-labs-ipo-the-next-connectivity-superhero-or-steamrolled),
[Financhill](https://financhill.com/stocks/nasdaq/alab/competitors)).

**The call: verify, then hold.** Highest conviction of the set (blind agent +
analyst agreed). The only caution is size — at ~$52bn it sits at the top of BIT's
range, so it's the least "mid-cap" of these names.

---

## 2. Coherent (COHR) — also a match

**What it does.** Builds the optical parts (transceivers and the lasers inside
them) that carry data as light between AI servers and across datacenters.

**Why the system flagged it.** Same demand as Astera, one layer over: when models
are spread across many machines, the links between machines need far more optical
bandwidth. The blind agent named Coherent in both technique areas.

**Who else plays here.** Lumentum (LITE) is the main rival, plus Broadcom and
Sumitomo on the component side and InnoLight and Eoptolink on finished modules.

**The edge.** Coherent makes the whole stack itself — over 20 years of in-house
laser (indium-phosphide) capability — and just brought up a larger, cheaper
6-inch laser-wafer line in Sherman, Texas, which lowers its per-unit cost. It was
also first to mass-produce 1.6-terabit transceivers, the next tier for big AI
clusters ([Chipstrat](https://www.chipstrat.com/p/coherents-vertical-integration-strategy),
[FinancialContent](https://markets.financialcontent.com/stocks/article/finterra-2026-2-23-coherent-corp-cohr-2026-deep-dive-the-16t-networking-supercycle-and-the-anderson-turnaround)).
Owning the laser supply is the durable advantage; the pure-play rival Lumentum
depends more on selling components to others.

**The call: verify, then hold.** Like Astera, high conviction and near the top of
the size range.

---

## 3. Fabrinet (FN) — new name, and the most interesting

**What it does.** The contract manufacturer that actually builds the high-end
optical transceivers the industry designs — including, in practice, the ones
Nvidia's systems use.

**Why the system flagged it.** This is the payoff of letting the agent run blind:
it walked one step down the supply chain from Coherent (who designs optics) to
who *physically makes* them. Nobody on our side had listed it.

**Who else plays here.** The big generalist electronics manufacturers — Jabil,
Sanmina, Celestica.

**The edge.** Those rivals are much larger but run at lower margins on
high-volume general electronics; Fabrinet's decades of specifically *optical*
manufacturing skill is a moat generalists struggle to cross, which is why it's
the primary builder of Nvidia's optical interconnects ([MatrixBCG](https://matrixbcg.com/blogs/competitors/fabrinet),
[Yahoo Finance](https://finance.yahoo.com/technology/ai/articles/fabrinet-becoming-quiet-winner-ai-125000082.html)).

**The one real risk to check.** Customer concentration: Nvidia was about 28% of
last fiscal year's revenue and the top ten customers about 86%. If Nvidia shifts
optical strategy, it hits Fabrinet hard — an analyst must weigh this before
buying.

**The call: look into.** The most compelling *new* find — a clean "picks and
shovels" play at a genuine mid-cap size (~$17bn) — with one concentration risk to
size up first.

---

## 4. Credo (CRDO) — new name, strong niche

**What it does.** Makes "active electrical cables" — copper cables with a small
chip in the connector that cleans up the signal — used to wire AI racks together.

**Why the system flagged it.** The mixture-of-experts technique drives huge
short-range traffic inside a rack; Credo's cables are built exactly for that.

**Who else plays here.** Astera (its most direct rival, above), plus Broadcom,
Marvell, and cable maker Amphenol.

**The edge — the "why this one" you asked for.** Credo effectively pioneered the
active-electrical-cable category and is projected to hold roughly 75% of that
segment. Its cables use much thinner copper, reach farther (up to 7 metres), cut
cable bulk by up to ~75%, and use around 50% less power than optical links — and
in datacenters, power is the number-one limit. Microsoft and Amazon are already
deploying them ([Chip Stock Investor](https://chipstockinvestor.com/credo-technology-ai-data-center-tech-momentum-headed-into-2026/),
[Yahoo Finance](https://finance.yahoo.com/technology/articles/active-electrical-cables-driving-credos-134400439.html)).
Against Astera, the two split the field: Astera leads in retimer chips, Credo in
cables — so they're less "which one wins" and more "two different bets."

**The call: look into.** Not yet promoted to the report — it's a staged candidate
so you can see the review gate in action. The power-saving angle is the strongest
single edge story in the set.

---

## 5. Modine (MOD) — the mid-cap way to play cooling

**What it does.** Makes cooling and thermal systems; its datacenter cooling line
is the AI-relevant part.

**Why the system flagged it.** More thinking at answer-time means AI chips run
hot far more of the time, and all that heat has to be removed. This is the only
name in the set that rides *heat* rather than chips or data — a genuinely
different angle the system found on its own.

**Who else plays here.** Vertiv (VRT) is the big incumbent — and it's *already in
our mega-cap ticker list* — plus Munters, Eaton, and Schneider.

**The edge.** Modine is the mid-cap way to play the same cooling demand as
Vertiv, and it's growing fast off a smaller base: its datacenter revenue hit
about $1.1bn last fiscal year, up ~73%, and management guides to 50–70% annual
growth in that business ([Yahoo Finance](https://finance.yahoo.com/news/vertiv-vs-modine-stock-edge-133600659.html),
[EnkiAI](https://enkiai.com/data-center/modine-liquid-cooling-supermicro-rival/)).
Vertiv is the safer, bigger name; Modine is the higher-growth, smaller one — which
is exactly BIT's mandate band.

**The call: look into.** The cleanest fit for the "mid/large-growth, outside the
index" mandate, and a natural pair-trade discussion against the Vertiv we already
track.

---

## 6. Supermicro (SMCI) — the one we pass on

**What it does.** Builds AI servers, including liquid-cooled racks.

**Why it's here.** The system re-found it from the "more thinking at answer-time"
demand — which is honest of it. We include it to show the human gate working: the
agent doesn't know our view, surfaces the name, and a person vetoes it.

**Why we pass.** The reasons are on the record: a 2024 short-seller report on its
accounting, a delayed annual filing and an auditor change; gross margins squeezed
from the mid-teens toward ~9–11% as Dell and HPE compete harder on price; and a
weak recent cash-flow and inventory picture (about $11bn of inventory, heavy cash
use in the latest quarter) ([Kalkine](https://www.kalkine.com/news/premium/super-micro-computer-smci-stock-analysis-2026-ai-server-boom-accounting-aftermath-and-where-the-real-risk-sits),
[Yahoo Finance](https://finance.yahoo.com/markets/stocks/articles/smci-overcome-rising-inventory-cash-132500773.html)).

**The call: pass.** Kept out of the mid/large-growth exposure lines on purpose.
(SMCI still shows up elsewhere in the report as xAI's public proxy — that's the
deterministic value-chain map, not an exposure recommendation.)

---

## What the other signals say (supporting context)

The company theses don't stand alone — the rest of the system backs them up:

- **The demand is real, not just talked about.** The usage data (from OpenRouter)
  shows inference genuinely growing: several models climbing, including a broad
  rise for Alibaba's Qwen, alongside Qwen shipping new agent models. Rising real
  usage is the demand that every company above is ultimately levered to.
- **A mixed read only the combined system catches.** Google DeepMind is *losing*
  senior researchers (4 of the 8 confirmed moves are people leaving DeepMind for
  OpenAI and Anthropic) — yet its Gemma model's usage is *rising*. Talent and
  product are pointing opposite ways at the same lab; you only see that by looking
  at people and usage together.
- **Where talent is pooling.** Those departures concentrate at OpenAI and
  Anthropic, which sit close to Microsoft and Amazon — a slow structural signal
  worth tracking, not a trade on its own.

## How much to trust this

- The **names** are pipeline output, found blind and checked for citations; two of
  the six (Astera, Coherent) were independently confirmed by an analyst pick,
  which is the strongest validation available.
- The machine citation check rated the discovery sources **weak** — not because
  the claims look false, but because company investor pages block automated
  readers. An analyst should confirm each segment and market cap directly before
  acting.
- The **competitive analysis here was added by hand and cited**, and is
  screening-grade. Turning any "look into" into a buy needs the normal next step:
  financials, valuation versus peers, and margin trends over time.
- A pipeline stage to produce this competitive step automatically (rivals + a
  cited edge, same discipline as the rest of the system) is **built and tested**
  but not yet run live — see the compare stage in `architecture.md`. Running it is
  a deliberate, budgeted next step.
