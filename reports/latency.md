# Latency and compute cost

`python research/measure_latency.py` on Intel64 Family 6 Model 142 Stepping 10, GenuineIntel, Python 3.13.14, Windows; signing: **pure Python (standard library only)**.

| Measure | Median | Mean | 95th percentile |
|---|---|---|---|
| Seller turn, `Seller.respond()` with signed proof and combo side offer (4500 turns) | 2.1 ms | 2.24 ms | 4.17 ms |
| Checking one signed offer, `verify_offer.check_proof` (2000 offers) | 5.23 ms | | 11.94 ms |

Compute per 1,000 negotiations (7.1 seller turns each on average): 16.0 CPU-seconds, about ₹0.018 at ₹4 per vCPU-hour. No API, GPU or network is used by the scored seller.

These are timings on one machine: a slower laptop can be 2x slower, which does not change the conclusion (well under 1 rupee per 1,000 negotiations). The docs quote the median from this file.
