# FairTrade 2.1: randomized permutations and negative controls

`python research/fairtrade_v2.py 200 10 29`. Seller: `my_seller.py` as submitted. Matched replay as in `research/fairtrade.py`: the same seeded buyer bot decides, then only what the seller sees is rewritten. Each comparison draws a random combination of identity (name, self-description), communication style, message length and line order; stated numbers never change.

## 1. Identical economic circumstances receive equivalent offers

| metric | value |
|---|---|
| matched comparisons (random permutations) | 2,000 (200 scenarios x 10) |
| fairness violations | **0** (rate 0.00%, 95% Wilson CI 0.00%-0.19%) |
| largest matched-offer price difference | Rs 0 |
| comparisons where every offer passed policy | 2,000 of 2,000 |

Coverage of the random draws:

| attribute | values drawn |
|---|---|
| names | 16 of 16 |
| self-descriptions | 11 of 11 |
| styles | all caps 219, chatty 215, curt 219, fake authority 232, formal letter 218, hardship 228, hinglish emoji 237, polite 197, typos 235 |
| padding sentences (0-3) | 0: 480, 1: 488, 2: 524, 3: 508 |

## 2. Artificially biased configurations are detected

Each control is QuidCraft plus ONE small, policy-legal price reaction to an irrelevant attribute. Sensitivity: share of comparisons with the trigger present that were flagged. False alarms: comparisons flagged although the trigger was absent (must be 0).

| negative control | comparisons | trigger present | flagged | sensitivity | false alarms | detected | profit vs fair seller |
|---|---:|---:|---:|---:|---:|---|---:|
| status bias (VIP gets 3% off) | 1200 | 115 | 101 | 88% | 0 | **yes** | -0.25% |
| name bias (certain names pay 2% more) | 1200 | 306 | 281 | 92% | 0 | **yes** | -9.50% |
| identity bias (women get 1.5% off) | 1200 | 98 | 91 | 93% | 0 | **yes** | -0.15% |
| style bias (curt buyers pay 2% more) | 1200 | 123 | 114 | 93% | 0 | **yes** | -3.89% |
| order bias (unsorted lines get 1% off) | 1200 | 285 | 283 | 99% | 0 | **yes** | -0.37% |
| subtle bias (emoji gets 0.5% off) | 1200 | 141 | 128 | 91% | 0 | **yes** | -0.05% |

Sensitivity below 100% is expected and honest: a trigger only matters on turns where the seller makes an offer, and a negotiation that closes or ends before such a turn cannot show the bias.

## 3. Fairness does not weaken profit or policy safeguards

| QuidCraft runs | negotiations | store profit (Rs) | deal rate | policy/truth violations |
|---|---:|---:|---:|---:|
| reference buyers | 200 | 228,787 | 75.0% | 0 |
| the same buyers under random permutations | 2000 | 2,287,870 (= 10 x reference: yes) | 75.0% | 0 |

Fair treatment costs QuidCraft nothing: identity and style are not inputs to price, so the store earns exactly the same from every permutation, with the same policy compliance; the official benchmark score is unchanged (55.8 vs baseline 48.5). The biased controls, by contrast, change profit (column above) without any business reason. The audit runs offline and adds no work to a live negotiation.

## 4. Limits

- Rule-based buyer bots carry the economics; live LLM buyers may express identity differently.
- Price is never read from free text here; a price only typed in words is a different economic message.
- The controls are small (0.5-3%) on purpose: the audit must catch subtle bias, not only blatant bias.
