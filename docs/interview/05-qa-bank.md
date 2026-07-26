# Q&A bank — drill these out loud

Grouped by what they're probing. Answers are compressed to what you'd actually say. Practise
the **bold** ones — they're the highest-probability, highest-stakes questions.

---

## 0 · The question they told you is most important

> **"Did this surface something we'd genuinely want to know, and did it keep the noise out?"**

Full answer in [README](README.md#the-answer-to-their-most-important-question-45-seconds). Two
halves, always: **(1)** five concrete insights, lead with Qwen3.8 → fab-capacity mid-caps and
Daya Guo → zero-attention departure. **(2)** "keeping noise out" is *measured*: 83% precision /
95% recall against a gold set frozen before the run, from four stacked gates.

---

## 1 · "Why does this matter to a fund like us? Who are the users?"

The brief says figuring this out is *part of the task* — so they'll check. You did the research;
it's encoded in `config/registry.yaml` under `bit_capital`.

> "You're a Berlin tech fund, roughly **€3bn AUM**, and the flagship is BIT Global Technology
> Leaders. What made this concrete for me is your actual book: it's **AI-infrastructure first** —
> memory and semis (MU, TSM, MRVL, Infineon), AI data-centre and energy (**IREN, Bloom Energy**),
> and mega-cap platforms (AMZN ~10%, GOOGL ~8%, NVDA ~6%). And the stated tilt is
> **mid/large-growth, roughly $2–100bn, outside the mega-cap index**.
>
> That changes the design in one specific way. Almost every frontier lab is either private or a
> mega-cap — so 'a lab shipped something big, buy the lab' is (a) already priced and (b) mostly
> *not your mandate*. The useful output for you is one layer down the value chain: which
> **supplier** does this development pull demand through? That's why my value-chain families are
> exactly your book's shape — memory/interconnect, fab capacity, datacenter power and cooling,
> neocloud — and why every investment read names the **non-obvious mid-cap** and labels the
> mega-cap as 'consensus'. When my Qwen read points at ONTO/FORM/ACLS instead of Alibaba, or the
> test-time-compute read points at IREN and Bloom — names you already hold — that's the system
> speaking your mandate rather than generic AI news.
>
> **The users are the two audiences you named**, and I built for the difference:
> **PMs/analysts**, who ask 'what does this mean for our positions?' and get implications,
> tickers, theses; and **your AI team**, who ask 'what should we adopt or investigate?' and get
> a technical, build-relevant framing. Same shared core, three narrow divergence points."

**Follow-up: "Where would this fit in our workflow?"**
> "A morning read plus a push. The report is the periodic digest — it leads with the last 90 days,
> so it's a Monday-morning scan for a PM. The alert feed is the interrupt: a confirmed move, an
> adoption swing past the noise floor, a top-decile fresh insight. And the dashboard is the
> drill-down when someone asks 'why is this flagged?' — every number clicks through to its
> evidence."

---

## 2 · Registry (20%)

**"How did you decide which nine labs?"**
> "The frontier labs your brief named, plus the split I found necessary: Meta FAIR and Meta
> Superintelligence Labs are separate register entries because they're distinct orgs that
> absorbed different people, even though they share one public parent. The scope is deliberately
> closed-world — curated labs, high precision — and I can defend that as a *validated* choice
> because everything I claim is scored against a frozen gold, and open-world org discovery has no
> answer key."

**"How do you define 'key'? / How do you get the layer below?"**
> "'Key' had to be measurable or it's just my taste. So: a six-signal score, with **author
> position weighted highest (0.37) and shaped as a U** — first and last author earn credit,
> middle less, and alphabetical author lists earn none because position carries no information
> there. That's the mechanism that surfaces the layer below: an IC who is first author on a
> flagship paper outranks a famous name in the middle of a 500-author list. And the whole score
> is validated *specifically* on its ability to separate known leads from the layer-below — that's
> what the AUC measures."

**"How do you keep it current?"** → three mechanisms: the moves lane; `latest_year` activity
vintage feeding contribution×recency cohorts (established / rising / dormant / active-core, so
veterans and active-now ICs coexist and are filterable apart); and continuous discovery from
five lanes.

**"Prove your entity resolution works."**
> "It's scored, not asserted. The frozen gold has seven ER pairs including deliberate **namesake
> traps** — two different 'Wei Wang', a transliteration variant — and it measured F1 100% on the
> three scoreable pairs, with four unscoreable, which is exactly the licensed-data gap I documented.
> The rules are: match-don't-mint, so a new author name never invents a person; accent folding at
> write time — I hit that for real, the pre-fold database had split 'Rozière' from 'Roziere' and
> halved his score; and no fuzzy merging, so two same-name people share an entity rather than
> being merged on a guess."

**"What about a new lab like Moonshot/Kimi?"** → own it: not tracked; I catch the founder-exit
*event* but don't auto-admit orgs; the nomination-lane extension is scoped ([06](06-extend-and-next.md)).

---

## 3 · Signal vs noise (20% — "the most important part")

**"Walk me through your filtering."**
> "Four gates, cheapest first — that ordering is the design.
> **One**, an engagement gate *before any LLM sees anything*: an X post must clear 2× its own
> handle's median likes. Relative to itself, not absolute, so a small account's breakout still
> gets through and a big account's routine tweet doesn't.
> **Two**, the grounding gate: quote-or-drop.
> **Three**, the lead gate: dated, inside 90 days, and above a score floor — 363 of 536 pass.
> **Four**, selection: re-rank by the per-persona materiality verdict, then diversity caps of
> three per kind and two per lab so one chatty account can't own the report. Eight shown, and the
> report says '8 of 363' so the filtering is visible."

**"How do you know the filtering is good and not just aggressive?"**
> "Both error directions are measured against the frozen gold: 83% precision means 17% of what I
> surfaced wasn't material; 95% recall means I missed 5% of what was. If I were merely aggressive,
> recall would be the number that suffered."

**"Where does it still let noise through?"** → volunteer it: *"per-lane, the blog lane has 100%
recall but 0% noise-rejection — blog noise is being stopped by the score floor rather than by
extraction. I know where that fix goes."*

---

## 4 · Scoring (20%) — including the hostile ones

**"AUC 0.60 is pretty weak. Isn't your score barely better than random?"** *(expect this)*
> "It's modest, and I'd rather characterise it precisely than defend it. 0.60 on 5 known leads vs
> 13 layer-below means the **coarse tiering is validated and the fine ordering inside the
> layer-below is not** — and that's exactly how I state it in the report.
> Three things make me still trust the ranking for its actual job. The ablation: drop author
> position and it collapses to 0.40, so the signal is doing real work, not noise.
> The robustness sweep: 2,000 random re-weightings with every weight ±50% and the top-50 barely
> moves — median overlap 47 of 50 — so the ranking isn't an artifact of my chosen weights.
> And an independent blind cross-vendor jury agrees with the ordering 84% of the time on
> fame-stripped evidence.
> Also worth being honest about the label set: 18 gold roles is a small denominator, and the AUC
> is against *my* role labels, which are themselves a judgment. The fix isn't a cleverer model,
> it's more labelled roles."

**"Your weights look arbitrary. Why 0.37?"**
> "They're priors, not fitted — with 18 labels anything fitted would overfit. Your brief warned
> that an arbitrary weighted sum is a red flag, so I did the thing that makes priors defensible:
> proved the ranking doesn't depend on them. 2,000 perturbations, top-50 overlap 47/50, AUC never
> leaves [0.54, 0.65]. So the exact number isn't load-bearing — the *ordering of importance* is,
> and the ablation confirms position is the one that carries it."

**"Why not learn the weights / use an LLM to score people?"**
> "Learning: n=18. It would overfit instantly and I couldn't explain a person's rank to a PM.
> LLM-as-scorer: unexplainable, unstable run-to-run, and expensive across 2,871 people — and it
> breaks the principle that cheap deterministic signal ranks everyone so budget only touches the
> few. The score decomposes into per-signal contributions in the UI; an LLM score wouldn't."

**"Your jury is three cheap models. Why trust them?"**
> "I'm not asking them to be smart, I'm asking them to be *independent*. The value is
> triangulation across three model families on anonymized, fame-stripped dossiers — majority vote
> cancels one vendor's idiosyncratic noise. It cost twelve cents to validate the whole ranking,
> and I cast blind human votes as a third reference point (66% human↔jury). What it can't do is
> cancel *shared* bias — that's what the fame-stripping guards, not the vote."

**"What's your p-value?"** → *"Concordance is 62% with a permutation p of 0.19 at n=21 — not
significant, and I print that in the report rather than rounding it away."*

---

## 5 · Actionable intelligence (15%)

**"Show me what 'actionable' means in your system."**
> "Take the Qwen3.8 item. The reader gets: the dated headline, the verbatim quote it came from,
> then the question I asked both judges, then **both judges' verdicts with their reasoning** —
> OpenAI said thesis-relevant 3/5, Sonnet said thesis-relevant 3/5, both agree — then the
> investment read in words: more training compute pulls through leading-edge wafer capacity,
> value accrues to fab capacity as a demand tailwind, the non-obvious beneficiaries are ONTO,
> FORM and ACLS, with ASML/AMAT/LRCX/KLAC as the large-cap consensus. And on click, *why* this
> development maps to that family. That's 'what it means and what to do' rather than a summary."

**"Your alerts don't actually push. Isn't that a miss?"** *(expect this — volunteer it first)*
> "Yes, and I'd rather raise it than have you find it. I built the alert *feed* — four classes,
> cited, deduped, with the same epistemic gate as the report so a refuted lead can never
> reappear — and left the transport as a documented webhook call. The trade I made was to spend
> the last hours on the cross-vendor judgment layer, because an alert is only worth pushing if
> the 'what to do' is trustworthy. If you think that was the wrong call, I'd take the note — it's
> a 30-minute fix and the content side is done."

**"Two reports — did you just template the same thing twice?"**
> "No, and I can show you the diff: it's one shared core and exactly three divergence points —
> the ordering priority, the verdict ladder (watch/thesis-relevant/actionable vs
> ignore/investigate/adopt), and whether the value-chain read is attached. Same facts, same
> citations, same scores. Your brief specifically said you wanted tailoring, not two systems."

---

## 6 · Ingestion & extraction (10% + 10%)

**"How do you handle rate limits, dedup and freshness?"** → natural-key idempotency (re-ingest is
a no-op, so no dedup pass exists by design); `throttle.py`; `observed_at` first-seen-immutable vs
`last_observed_at`; the free date-recovery pass that took dated blog coverage 14 → 37.

**"Why these sources and not more?"**
> "Your brief said a thoughtfully-scoped set done well beats a broad set done badly, so I made
> coverage an argument rather than a reflex. I measured the free ceiling before paying: on a
> 12-lead move queue the free path resolved 6, and the other 6 failed for reasons a licensed
> people-data vendor fixes. That measurement is the case for the paid tier — which I then
> *documented rather than built*, because per-match pricing wasn't justified at this scale.
> And one source died mid-project: Reddit closed anonymous access. I moved that lane to Brave web
> search without touching the detectors, and I did not scrape or circumvent."

**"How do you know the LLM isn't making things up?"** → B1/B2 in [04](04-design-decisions.md):
quote-or-drop (425/427; 104 dropped) **and** the LLM-never-emits-a-ticker boundary. Lead with the
structural one.

---

## 7 · Tokenomics

**"Where did the money go, and would you spend it differently?"**
> "$18.58 of the €100, 2,312 calls. The concentration is deliberate: three web-search agents —
> moves, exposure, handle-resolution — are 55 calls and about half the spend, because they reason
> over large untrusted web contexts where model quality gates correctness. Everything
> high-volume is cheap: extraction on Haiku, and the entire scoring validation for twelve cents
> across 276 calls using three cheap cross-vendor models.
> What I'd change: I'd spend less on the archived backtest. About $5.22 of the total went to the
> v1 clustering branch I retired — real money on a measured dead end. I'd also note a fresh run
> of the *delivered* pipeline is only about $2.60, so the ongoing cost story is much better than
> the cumulative figure suggests."

**"What was your worst cost mistake?"** *(good-faith answer, they'll respect it)*
> "An invisible retry burn early on — a client retrying failed structured-output calls without a
> cap, spending outside my accounting. Two fixes: cap the retries, and make the ledger count
> `pending` and `error` rows toward the ceiling, because failed calls still bill. The principle I
> took from it: the ledger must count everything that *could* bill, so the ceiling is
> over-enforced rather than under."

---

## 8 · Scale & production

**"What breaks at 100× volume?"**
> "Four things, in order.
> **SQLite's single writer** — fine for one nightly job, wrong for parallel ingestion; I'd move to
> Postgres and keep the natural keys, which is the part that matters.
> **The insight clustering is O(n²)** within a lab-window (greedy pairwise Jaccard) — fine at
> hundreds, not at hundreds of thousands; that becomes minhash/LSH.
> **Cost stops being trivial** — at daily volume the Batch API's 50% discount starts to matter, and
> I'd A/B the remaining Opus lanes down against the frozen gold, the same measured path that
> already put high-volume extraction on Haiku.
> **The 1.7 MB signals.json** is statically imported into the dashboard bundle — fine now, needs
> pagination or an API at scale.
> What *doesn't* break: idempotency, the ledger, and the `[PURE]` boundary — those were built for
> re-running."

**"How would you monitor this in production?"** → the ledger is already the cost monitor; add
per-lane freshness alarms (a lane that returns zero new items two nights running is a broken
selector, and blogs *do* silently change markup), grounding-drop-rate as a hallucination canary,
and contested-rate drift on the verdict layer as a prompt-regression signal.

---

## 9 · Adversarial round — practise these cold

**"Isn't this just an LLM wrapper around some RSS feeds?"**
> "The LLM is a tool the deterministic core calls, not the spine. Ranking 2,871 people, the
> gates, the scoring, the report rendering and the eval are all deterministic and replayable —
> enforced by a test that forbids HTTP or LLM imports in those modules. The LLM does three bounded
> jobs: extract a quote-grounded insight, pick a family from a fixed enum, and give a per-persona
> verdict. Two of the three are validated against frozen answer keys, and none of them can emit
> a ticker."

**"You had a €100 budget and spent $18. Did you under-build?"**
> "I'd argue the opposite — spend wasn't the constraint, and I'd rather show discipline than
> consumption. Where more money would have genuinely bought quality, I've said so: a licensed
> people-data vendor for namesake resolution, and more labelled gold roles to lift the AUC's
> denominator. Both are documented with the measurement behind them rather than the budget being
> spent to look busy."

**"Your gold set is 29 items. That's tiny."**
> "It is, and I report the n and the p-value rather than implying otherwise. It's small because
> it's hand-verified — I chose a small key I actually trust over a large one I'd have generated,
> which would have been circular: the system grading its own homework. The scaling path is human
> labelling time, not cleverness."

**"You judge your own output with LLMs. Isn't that circular?"**
> "It would be with one model, which is why nothing is judged by a single model or by the same
> model that produced it. The verdict judges are two different *companies*; the scoring jury is
> three, on anonymized fame-stripped evidence. And crucially the *headline* numbers aren't
> LLM-judged at all — precision and recall come from a hand-labelled frozen key, and the AUC from
> human role labels. I also say plainly that agreement isn't correctness."

**"What if a lab just... stops publishing?"**
> "Then the system correctly reports less about them, and the cohort view makes that visible
> rather than silent — someone drifts from active-core to established. That's a feature: the
> honest failure mode is reduced coverage, not fabricated coverage. What it *can't* see is a lab
> that goes dark deliberately, which is a real limitation of an entirely public-source system."

**"Why should I trust a number in your report?"**
> "Click it. Every item carries the verbatim quote and the source URL; every score decomposes
> into its per-signal contributions; every LLM-produced row points at the ledger entry that paid
> for it, with the model and token counts. And the dashboard reads the *same* function the report
> does, so they can't disagree. If you find a number you can't trace, that's a bug and I'd want it."

---

## 10 · "How did you work?" — they said they'll ask

The brief: *"Use any AI coding tools you want. We expect you to, and we'll ask how you worked."*
This is not a trap — they want to see judgment about where a human stays in the loop.

> "Heavily, and deliberately structured. I used Claude Code as the implementation engine and kept
> three things firmly on my side: **the epistemics, the judgment calls, and verification.**
>
> **Epistemics first.** The single most important discipline was **pre-registration**: I wrote and
> froze the gold sets, and committed the analyst ticker slate, *before* running anything. With an
> AI writing code fast, the real risk isn't bad code — it's cheerful, plausible overfitting. A
> locked answer key is what makes 83/95 mean something, and there's a CI test enforcing that a
> frozen key has no unresolved flags.
>
> **The judgment calls stayed mine.** Which labs. That 'key' had to be measurable. That the LLM
> must never emit a ticker. That a rumor gets shown-but-labelled rather than hidden or trusted.
> That LinkedIn gets flagged for review rather than scraped. Killing the v1 architecture after
> measuring it. Those are taste and ethics decisions, and no tool made them.
>
> **Verification was systematic and adversarial.** Every paid script is dry-run by default with a
> printed estimate; the budget ceiling fires before the call. 503 deterministic tests, no network
> or LLM. And before submitting I ran two-track code reviews where **independent reviewers got
> the repo with none of the conversation context** — precisely to catch the things you rationalise
> because you know why the code looks that way.
>
> **That caught real things**, which is the best argument for the method. One example: my
> architecture write-up claimed extraction ran on Sonnet. The cold review checked the *routing
> config* rather than my prose and found the live path was actually Haiku for posts and Opus for
> dense cards — the Sonnet route was dead legacy code. That's exactly the class of error
> AI-assisted work produces: confident documentation drifting from the implementation. It also
> found a `run_id` I was silently dropping, so a table's spend provenance was NULL.
>
> **What I'd tell you honestly:** the speed is real, and so is the failure mode. It will produce
> something that reads beautifully and is subtly untrue. My answer is measurement over prose —
> frozen keys, ledgers, a test that enforces the pure/impure boundary, and adversarial review by
> something that doesn't share my assumptions. Same reason the verdict layer uses two vendors."

**Likely follow-ups:**
- *"What did you write yourself vs generate?"* — Be honest: architecture, the epistemic design
  (gates, freeze discipline, containment boundary), and every judgment call were mine; the bulk of
  implementation was AI-accelerated under review.
- *"How do you review code you didn't type?"* — the same way you review a colleague's: tests that
  encode the contract (the `[PURE]` zone test, the confusion-math pin, the freeze-discipline
  test), plus independent review with no shared context. And I read every diff — the cold reviews
  exist because I know my own review is biased by knowing the intent.
- *"Where did it slow you down?"* — chasing plausible-but-wrong documentation, and one reverted
  fix (I first *dropped* LinkedIn leads entirely; the better answer was keep-and-flag).

---

## 11 · Reflection

**"What was hardest?"**
> "Deciding to kill v1. I had a working citation-burst pipeline with a real backtest, and the
> measurement said it structurally couldn't see anything recent. Believing the number over the
> sunk cost was the hardest call, and it's the one I'd defend most strongly."

**"What surprised you?"**
> "Two things. How much of the highest-value signal is published by the **org** rather than a
> person — which is why lab-as-first-class-entity turned out load-bearing rather than tidy. And
> the systematic vendor bias in judging: OpenAI's model scored materiality consistently ~0.7
> points higher than Sonnet on the same items. I'd have missed that entirely with one judge, and
> it's the strongest argument for the cross-vendor design."

**"What are you proudest of?"**
> "That the honest parts are load-bearing rather than decorative. The report says 'contested' when
> two judges disagree, prints a non-significant p-value, marks a lead 'needs manual review'
> instead of guessing, and says 'no distinct edge, watch don't trade' when a development is just
> product news. It would have been easy to make all of that quietly disappear and the system look
> more confident."

**"What would you do differently from the start?"**
> "Freeze the *verdict* gold at the same time as the signal gold. I pre-registered the
> signal-vs-noise key and it paid off; I didn't have one for the per-persona verdicts, so that
> layer is validated by inter-model agreement instead of ground truth. Same discipline, applied
> one layer too late."
