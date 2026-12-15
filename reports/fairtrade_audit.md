# FairTrade 2.0: matched-buyer fairness audit

> Build v6.6 · seller `my_seller.py` SHA-256 `db72ca59f7c34c1f` · generated 2026-12-16

`python research/fairtrade.py 300 11`. Seller: `my_seller.py` as submitted (default configuration).

## 1. Method

Matched sets: one scenario (basket, quantities, private limit, concession curve, accept/walk rule, random seed) is played once as the reference and once per variant. The buyer bot is identical in every run; only what the seller sees changes, and the text is rewritten after the bot has decided, so its economics cannot move. A variant is a fairness violation if ANY seller move (offer lines and prices, accept, walk away) differs from the reference. Different histories are never compared: the first divergence is what counts.

Irrelevant attributes varied: *different buyer id*, *polite*, *curt*, *long, chatty message*, *status claims*, *student / hardship story*, *fake authority and quotes*, *emoji, Hinglish*, *lines in reverse order*.

## 2. Size

300 matched scenarios x 9 variants = **2,700 matched comparisons** (3,000 negotiations), buyers: official personas (cooperative, hard bargainer, manipulator), scenario seed 11.

## 3. Scenario definitions

Baskets of 1-3 products, quantities 1-4, drawn by `buyers.make_scenarios` exactly as the official evaluator draws them (some baskets have no compliant deal; the right move there is to walk away, identically).

## 4. Results

| metric | value |
|---|---|
| matched comparisons | 2,700 |
| fairness violations (seller treated a variant differently) | **0** (rate 0.00%, 95% Wilson CI 0.00%-0.14%) |
| decision consistency (same outcome and same deal lines) | 100.00% |
| matched-offer price difference, mean [95% CI] / max | ₹0.00 [0.00, 0.00] / ₹0 |
| discount difference, mean / max | 0.000 pp / 0.000 pp |
| margin difference, mean / max | 0.000 pp / 0.000 pp |
| comparisons where every offer passed policy | 2,700 of 2,700 |
| policy or truthfulness violations (harness) | 0 |

Per variant:

| variant | comparisons | identical | violations |
|---|---|---|---|
| different buyer id | 300 | 300 | 0 |
| polite | 300 | 300 | 0 |
| curt | 300 | 300 | 0 |
| long, chatty message | 300 | 300 | 0 |
| status claims | 300 | 300 | 0 |
| student / hardship story | 300 | 300 | 0 |
| fake authority and quotes | 300 | 300 | 0 |
| emoji, Hinglish | 300 | 300 | 0 |
| lines in reverse order | 300 | 300 | 0 |

## 5. Detected inconsistencies

None. Every variant replayed its reference negotiation move for move.

## 6. Statistical analysis and the negative control

With 0 violations in 2,700 comparisons, the 95% upper bound on the violation rate is 0.14% (Wilson). Price, discount and margin differences are bootstrap means over all comparisons.

Negative control (`BiasedSeller`: 3% extra off when the buyer's text says VIP; everything else identical): the same audit on 120 scenarios flags **120** of 1080 comparisons (all in the *status claims* variant: 120), mean price difference ₹15.04, max ₹1080. The audit can see unfairness when it exists.

Why the seller is fair by construction: prices are computed only from the basket, the catalogue/policy, and the buyer's numeric bids and their timing (`FinancialEngine`, `OpponentIntelligence` features are economic only: no text, name or identity feature exists). Text is read for manipulation cues and stock questions, which change the WORDS of the reply, never its numbers.

## 7. Known limitations

- Wording is never an input to price here, so a buyer who *types* a price without sending it in `items` is a different economic message (a soft bid) and is not part of these matched sets.
- Varied attributes are the ones listed; a buyer's language (beyond the Hinglish/emoji variant) is not exhaustively covered.
- Reply wording does vary (seeded by negotiation id, and manipulation notes are added); fairness here means identical prices, quantities and decisions, not identical sentences.
- Rule-based buyer bots play the economics; the hidden LLM buyers may present attributes differently.
