# Cost, latency and scale

## Measured

Every figure in this table comes from one script and its report: `python research/measure_latency.py` →
`reports/latency.md` (machine named there). Other docs quote these numbers, rounded.

| | Value | Source |
|---|---|---|
| Seller latency, including the Ed25519 signature and ranking combo side offers (standard library only, pure-Python signing) | median 2.1 ms per turn, mean 2.24, p95 4.17 (faster with the optional `cryptography` package; not re-timed for this version) | `reports/latency.md` |
| Seller turns per negotiation | 7.1 on average | same run |
| CPU per negotiation | about 16.0 ms | 16.0 CPU-seconds per 1,000 negotiations, `reports/latency.md` |
| Throughput, one CPU core | about 62 negotiations a second (about 225,000 an hour) | 1 / 16.0 ms |
| Network calls, API keys, GPU | none | standard library only |
| Buyer-side check of one signed offer | median 5.2 ms, pure Python | `reports/latency.md` |

## Cost estimate (assumptions stated)

**Engine only, which is what we submit.** Assume a small cloud VM at about ₹4 an hour (check your provider's price). One core handles about 225,000 negotiations an hour (16.0 CPU-seconds per 1,000), so the compute cost is about **₹0.018 per 1,000 negotiations** (`reports/latency.md`). Even with 100 times overhead for the web server, logging and storage, that is under **₹1 per 1,000**. In practice the cost is the server you already run.

**With the optional LLM wording layer (`llm/`, off by default).** This adds one model call per seller turn. As an illustration, assume about 700 input and 80 output tokens per call, prices of $3 and $15 per million tokens, and ₹88 to the dollar. That is about ₹0.29 a turn, or **₹2.1 per negotiation (₹2,100 per 1,000)**, plus 1 to 3 seconds of latency a turn. Our ablation found no score gain from this layer, so we recommend it only where a store wants richer wording. `llm/run_llm_eval.py --price-in --price-out` measures real tokens and cost with your own key.

| Setup | Cost per 1,000 negotiations | Latency per turn |
|---|---|---|
| Engine (submitted) | under ₹1 | about 2.1 ms |
| Engine + LLM wording | about ₹2,100 (assumptions above) | 1-3 s |

## Scale

- **Stateless per negotiation.** Each `Seller` instance holds one negotiation's state, so negotiations shard across processes or machines with no coordination.
- **Deterministic.** The same inputs give the same outputs, so every decision can be replayed and audited. This matters when a regulator or the store owner asks why a price was given.
- **Integration needs only data most stores already have:** list price, cost, stock and a margin policy per category (`store.csv`, `policy.json`). `docs/integration.md` shows the website and in-store desk setups.

## Impact

A seller agent that never sells below margin, never invents scarcity and never deadlocks means a small store can let machine buyers negotiate 24x7 without a person watching every chat. On the official run it keeps 73.3% of list-price profit on its deals, against 67.3% for the baseline, and closes every deal where a compliant one existed.

## Before production (honest list in `docs/limitations.md`)

Transactional stock reservation, a POS/ERP connector, and tuning on real shopper data. Hosting steps: `docs/hosting.md`. A four-week pilot plan with measures and stop rules: `docs/pilot.md`.
