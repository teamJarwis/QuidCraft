# Latency and compute cost

> Build v6.6 · seller `my_seller.py` SHA-256 `db72ca59f7c34c1f` · generated 2026-12-16

`python research/measure_latency.py` on x86_64, Python 3.13.18, Linux; signing: **pure Python (standard library only)**.

| Measure | Median | Mean | 95th percentile |
|---|---|---|---|
| Seller turn, `Seller.respond()` with signed proof and combo side offer (4500 turns) | 1.35 ms | 1.46 ms | 2.73 ms |
| Checking one signed offer, `verify_offer.check_proof` (2000 offers) | 3.74 ms | | 5.2 ms |

Compute per 1,000 negotiations (7.1 seller turns each on average): 10.4 CPU-seconds, about ₹0.012 at ₹4 per vCPU-hour. No API, GPU or network is used by the scored seller.

These are timings on one machine: a slower laptop can be 2x slower, which does not change the conclusion (well under 1 rupee per 1,000 negotiations). The docs quote the median from this file.
