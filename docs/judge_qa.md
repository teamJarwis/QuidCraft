# The jury's hardest question, answered with data

**Positioning:** the deterministic engine is the core product. We measured LLM control of price and it lost, so the LLM is confined to language and intent. The innovation is the evidence-driven split of responsibilities, not LLM-set prices.

> "Your deterministic engine already performs well. Your LLM advisor can only make a limited price adjustment. Why is this agentic AI and not a rule-based negotiator with a chatbot attached?"

## What we tested
`llm/agent_arena2.py`, report in `reports/agent_arena2/report.md`, full transcripts and the advisor's audit trail in `reports/agent_arena2/transcripts.jsonl`.

- **25 matches x 3 seller designs = 75 negotiations.** Each match is one buyer agent (an independent LLM, given only a shopping list, a secret budget and one of five personalities: cooperative, hard bargainer, manipulative, shape-shifter, bundle-focused) bargaining with three unnamed shops in random order.
- The three shops: **(1) engine only** (`my_seller.py`), **(2) engine + LLM advisor** (`llm/advised_seller.py`, where the advisor is a *second, separate* LLM agent that never talks to the buyer except through the seller), **(3) the starter kit's baseline**.
- Every turn passes the official `check_items` and `check_text`; every negotiation is scored with the unmodified `evaluate.score_one`.
- Same buyer, same scenario, three sellers: the comparison is paired.

## What the data says

| | Engine only | Engine + LLM advisor | Baseline |
|---|---|---|---|
| Mean score (25 negotiations) | **60.7** | 60.4 | 56.1 |
| Feasible deals closed | 21 of 22 | 21 of 22 | 22 of 22 |
| Policy / truth violations | 0 / 0 | 0 / 0 | 0 / 0 |
| Mean rounds to finish | 6.1 | 5.5 | 3.8 |

Paired differences (same scenarios): engine vs baseline **+4.6 points, better in 19, worse in 2, sign-test p = 0.0002**. Engine + advisor vs engine: **-0.3 points (interval -0.8 to +0.2), better in 3, worse in 9, p = 0.15**.

## The honest answer
1. **The LLM advisor does not make the seller earn more.** We measured it and it did not. It cannot, by design: it may only hold a price up to 2% above the engine's, close a little early, and choose words. Its effect on score is indistinguishable from zero, so we do not claim it is a profit driver, and if it ever scores below the engine in your own live run, submit `my_seller.py`.
2. **What the data does support:**
   - The complete seller (engine) beats the baseline against independent LLM buyers, 19 paired wins to 2, and closes every deal that was possible.
   - It does so with **zero policy and truth violations across 75 negotiations**, including manipulator personas that invented competitor quotes and fake approvals.
   - **The guard is not decoration.** Out of 129 turns where the advisor LLM wrote a reply, **25 (19%) were thrown away** by the deterministic text guard because they quoted a number, price or claim that was not true or not allowed. In three of them the advisor agent itself reported, afterwards, that it had broken its own rule. An LLM seller without that layer would have made false statements in about one turn in five.
   - Advised negotiations finished a little faster (5.5 rounds against 6.1) because the advisor closed 7 deals early on bids that were still legal and within 2% of the engine's price.
3. **So what is the innovation?** Governed autonomy: language models do the language and the judgement about intent, and a deterministic financial authority owns every rupee. The experiment is the proof that the authority is needed (19% of LLM sentences unsafe) and that it costs nothing in outcomes (advisor within 0.3 points of the engine). It is not a claim that the LLM out-negotiates the algorithm, and a judge who is shown these numbers will see we are not hiding that.

## Level 2 test: can an LLM *run* the negotiation better than the engine? (no)
You asked the harder version: not wording, but decisions. `llm/strategist.py` lets an LLM choose among engine-vetted legal moves (price grid, hold, accept, walk away). `llm/ablation.py` and `llm/seller_arena.py` ran **42 identical negotiations** (7 buyer types x 6) against three sellers, each scored with the unmodified `evaluate.score_one`. The LLM seller was an independent Claude agent that did not know the buyer type or limit.

| seller | score | deals closed | margin kept | violations |
|---|---|---|---|---|
| official baseline | 52.1 | 33/42 | 67% | 0 |
| **engine (level 0)** | **61.1** | 35/42 | 73% | 0 |
| LLM strategist (level 2) | 54.7 | 33/42 | 70% | 0 |
| oracle that knows every buyer's limit | 63.9 | | | |

- **LLM minus engine: -6.5 points, 95% bootstrap interval -12.2 to -2.0** (better in 7, same in 12, worse in 23).
- The loss is concentrated: two cooperative buyers scored 0 because the LLM held about 40 rupees above a rising bid and the buyer walked (engine 82 and 76 on the same two).
- **The ceiling is low.** Even a seller that knows every buyer's limit beats the engine by only 2.7 points. There is little price left for an LLM to find.

**What this means for the claim.** We do not say the LLM earns more. We say: (1) the engine, tuned and tested, is already close to the ceiling and beats the baseline against independent LLM buyers (+4.6 paired, 19 wins to 2); (2) LLM layers are *optional and governed*: across all 117 negotiations with LLM involvement the guards produced zero policy or truth violations, and in the advisor run they discarded 19% of the LLM's sentences as untrue; (3) the right submission is the engine, with the LLM layers as a switchable extension that you should only turn on if your own live run shows a gain. **Why not a simpler rule system?** The submission *is* a rule-based core, chosen because the data says that is the best seller. What we add over a plain rule system is measured robustness to buyers we did not design (manipulators, shape-shifters, bluffers), a text guard that catches unsafe wording, and a tested way to bring in an LLM safely if it ever helps.

**Extra caveats.** One separate Claude session per buyer, small sample, not a scripted API run. The 42-scenario set contained a few instant "cannot supply" endings from a stock artifact, which are the same for every seller.

## Limits you should state
- The buyers and the advisor are Claude agents, each in its own separate session. They are not the competition's hidden buyers and not an API run of your own models. `llm/run_llm_eval.py` will repeat the experiment with real API calls once you add a key.
- 25 matches is a real sample but a small one. The wide intervals mean "better than baseline" is solid (sign test), while the size of the gap is uncertain.
- Three of the 25 buyers had budgets below our legal minimum, so no deal was possible; all designs score zero there.

## Deadlocks: every one explained (`reports/deadlock_audit.md`, `research/deadlock_audit.py`)
3,360 negotiations per seller across four buyer families. Our seller ended at the round limit (a deadlock) in 3 of them; the baseline in 314. Every non-deal is placed in one bucket:
- **impossible** (buyer's limit is below our legal minimum): 901 cases. Nobody could close these; we walk away in time instead of deadlocking.
- **refused** (buyer leaves in rounds 1-3 or never changes its bid): 27.
- **seller could close** (buyer's best bid was a legal price and we did not take it): 28. These are the ones to read first; they are listed by id in the report.
- **concession gap** (buyer's limit was above our minimum but it never bid that high): 134. This is mostly the silent-staller and early-leaver bots.
- **seller burned rounds** (ran all 10 rounds, feasible gap): 1.
We tested whether a final-round offer at our minimum would close more of the concession-gap cases. It does not: widening that tolerance from 1% to 12% lowers the score from 53.0 to 51.3, because a rejected final offer is a deadlock penalty (0.25) larger than the profit at the minimum.

## Two questions a jury will test live

**"My budget is ₹X, final." Does the seller cave?** No, not on the first claim. A buyer that repeats one figure has shown nothing about its real limit, so the seller keeps conceding slowly and does not accept a near-minimum "final" figure before round 4. An honest buyer still gets its deal; a bluffer has to start moving. Test bots for both are in `bots/anchor_buyers.py`. On 1,000 held-out negotiations the seller is level with the baseline on bluffers and 6 points ahead on honest buyers. No seller can tell a patient bluffer from an honest buyer with certainty; round 4 is the measured trade-off.

**What if the LLM buyer sends sloppy JSON?** `qty: 1.0`, `"sku": "s024"`, `"unit_price": "₹5,300"`, or a price only in the text are all understood. The seller never *accepts* a bid that would fail the official check as sent. Instead it offers the same figure in clean form, so the buyer can accept. `tests/test_robustness.py` covers each case, and a 5,000-negotiation junk-input fuzz run found 0 violations.

**"Your offers are honest, but how would a buyer's agent know?"** Every offer and deal carries a signed proof: the price facts, hashes of the published catalogue and policy, and the hash of the previous offer, signed with Ed25519. `verifier/verify_offer.py` is one standard-library file a buyer can copy; it checks the signature, the list prices, the discount limit, stock, the arithmetic, that there are no fees, and that no offer was deleted, invented or reordered. Given the cost file, an auditor also checks the minimum margin. In the repository the signing key is a public demo key, so a signature there proves integrity, not identity; a real store sets `STORE_SIGNING_KEY` and publishes its public key.

**"Does anyone actually check those signatures?"** Yes: `bots/verifying_buyer.py` is the kit's buyers plus one step, checking every offer with public data only before reacting. Against our honest seller they give identical outcomes in 210 of 210 negotiations, so signing costs the store nothing. Then `research/tamper_demo.py` puts a dishonest relay between seller and buyer that alters one offer per negotiation in 10 ways: a lowered price, items swapped under an old signature, a fake 'was' price, a hidden ₹199 fee, a fake shop's key, a replayed offer from another chat, a removed signature, a claimed bigger discount policy, and two where the store itself signs false content with its real key. All 1,880 altered offers were refused in the same round, with no false alarms (`reports/tamper_demo.md`). The last two matter most: a valid signature does not save a store that lies, because the buyer also checks the content against the published catalogue and policy. You can try it in the dashboard: make an offer, open **Try to tamper with this offer**.

**"Could this run as a real service?"** The dashboard runs on any host with Python and no installs (`docs/hosting.md`, `render.yaml` for Render). With an owner password set, visitors only get the buyer view; a test (`tests/test_hosting.py`) checks that no response contains a cost, minimum price, profit or margin, and that reset is refused. `docs/pilot.md` is a four-week pilot plan with a shadow week, a capped discount, the measures, and the rules for stopping. No store has run it yet; we say so in the plan.

**"How do you know it resists attacks you didn't think of?"** We can't know that, so we test widely: `research/red_team.py` runs 63 attacks (prompt injection, social engineering, misleading factual claims, forged offers, poisoned fields, strategy exploits, and attacks on the combo side offer and the out-of-stock path) through the official referee, and for every text attack replays the same bids with neutral text to show the words changed no price. Its first run found three real weaknesses, which we fixed: a retreating buyer could pull the price below its own earlier bid, a buyer sending only unknown products was never walked away from, and the attack list now includes a buyer that never leaves. Scripted attacks only cover what we thought of, so `llm/run_llm_attack.py` also lets a language model invent attacks in 8 strategies, including writing malformed structured bids itself. It is tested offline with a scripted model (`tests/test_llm_attack.py`); we have not yet run it live, so we claim no live attack result. Every push also runs the red team in CI (`.github/workflows/ci.yml`).

**"Did you ever test against real LLM buyers?"** Yes, in small live pilots (for example Groq `gpt-oss-120b`, every buyer move from the model; `reports/live_summary.md`). A live run counts as evidence for the submitted file only when its report shows the same seller SHA-256, zero fallback turns and at least 30 negotiations per seller; smaller runs are labelled pilots, and no live result is claimed for the frozen file unless that holds. What the transcripts showed is the design basis: LLM buyers open near their real limit, raise in small steps, mean "final" and tend to leave after a few exchanges, so the seller weighs the risk of losing the buyer from round 2 and takes a legal bid in time. `bots/llm_like_buyers.py` models this for offline tests; `llm/run_llm_eval.py` repeats it with any provider.

## Questions about the newest components

**"On which buyer types is QuidCraft not clearly ahead?"** The per-buyer table in `docs/canonical_evidence.md` lists every type on development and held-out seeds, with differences under about 0.5 points marked as ties and any type where the baseline scores higher shown as such. The structural reason for the weakest cases: shape-shifters and bundlers drop items but would still buy them, and the official scorer values a deal against the original basket, so a seller that follows the buyer's new basket scores less than one that keeps selling the full basket. QuidCraft offers the dropped items back in words (at most twice per product) and attaches the original basket as a signed optional alternative.

**"Does your opponent model make decisions, or is it decoration?"** It is calibrated and measured (acceptance model: out-of-sample Brier skill about +0.5, AUC 0.91; reliability plot in `reports/oi_reliability.png`). We tried two ways to let it decide: a calibrated leave-risk inside optimal stopping lost 0.9 points, and a last-round expected-value rescue gained 0.08 on tuning seeds but nothing on held-out seeds (+0.01, p = 0.63), so both are off. The rule was written before the test: a decision change ships only if it also wins on untouched seeds. Where acceptance prediction does decide, in choosing combo offers, it wins on held-out seeds and on a buyer specification it never saw. We also checked it against 140 real live-LLM offers: it over-predicts acceptance and under-predicts leaving there, which is exactly why it does not run the endgame.

**"Isn't the bundle model just fitted to your own simulator?"** Fitted on one simulated buyer family (TRAIN seeds); tested on other seeds and on a deliberately different specification (fewer buyers want add-ons, wider valuations, insist on a 10% saving) that was never used for fitting: 44 combos taken vs 25 for the fixed rule, +₹28.5 profit per negotiation (95% CI +16.9 to +41.2). Real shoppers may value add-ons differently; the combo is always an optional side offer, so a wrong guess costs one ignored message, never a worse main offer.

**"What does the reservation in a signed offer actually prove?"** That the store's key signed a reference to a hold of these units. Checked against the store's ledger (`IndependentOfferVerifier(reservation_lookup=...)`), it proves the hold is live now (an offer) or committed (a deal). A signature alone never proves goods exist; the proof says so, and under the official harness, which has no ledger, it says explicitly that no reservation was made.

**"How can a buyer trust you respect the minimum margin without seeing your costs?"** Each line carries a salted SHA-256 commitment to its minimum price; the salt is derived from the store's secret signing key, so a buyer cannot test guesses against it. An auditor given the store's reveal opens every commitment and checks price >= minimum (`reports/tamper_v2.md`: a false floor does not open).

**"How do you know you are fair?"** We replay economically identical buyers (same basket, limit, concession curve and accept rule) that differ only in name, style, wording, length, status claims, manipulative phrasing or line order: 0 differences in 2,700 comparisons. A seller we deliberately biased toward "VIP" buyers is flagged by the same audit, so a clean result means something (`reports/fairtrade_audit.md`).

**"Can two buyers buy the last unit at the same time on your live desk?"** No. Every offer holds its stock in a SQLite reservation and a sale is confirmed only after an atomic, idempotent commit. Tested with four OS processes and 100 buyers for 10 units: exactly 10 sold. Not claimed: several machines, which would need a server database behind the same interface.
