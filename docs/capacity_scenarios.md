# Capacity and cost scenarios

**Measured** figures come from `python research/measure_latency.py` (`reports/latency.json`) and one memory/size probe on the
same Windows laptop. **Projections** are arithmetic on those figures. A local microbenchmark is not production capacity:
the projections below ignore network, TLS, a database server, retries, bursts and operating-system overhead.

## Measured (one laptop, standard library only, pure-Python signing)

| Quantity | Value | Source |
|---|---|---|
| CPU per negotiation (7.1 seller turns on average, signing and bundle ranking included) | 16.0 ms | `reports/latency.json` |
| Seller turn latency | median 2.1 ms, p95 4.17 ms | same |
| Buyer-side check of one signed offer | median 5.2 ms (pure Python) | same |
| Peak Python heap while playing 210 negotiations in one process | about 10 MB | `tracemalloc` probe |
| Stored transcript per negotiation with full signed proofs | about 20.6 KB | `transcripts.jsonl` (4.1 MB for the 210-negotiation official run; the probe gave 20.6 KB each) |
| Model API cost of the scored seller | none: it makes no model calls | design |

## Projected (labelled projections, not measurements)

Assumptions: 16.0 CPU-ms per negotiation, 20.6 KB stored per negotiation (only if every transcript is kept), a server core at
about Rs 4 per hour, evenly spread load; peak traffic is often 5 to 10 times the average, so size for that.

| Negotiations per day | CPU time per day | Share of one core (average) | Storage per day (if all kept) | Compute cost per day |
|---|---:|---:|---:|---:|
| 1,000 | 16 s | 0.02% | 21 MB | under Rs 0.02 |
| 100,000 | 27 min | 1.9% | 2.1 GB | about Rs 1.8 |
| 1,000,000 | 4.4 h | 18.5% | 21 GB | about Rs 18 |

At 1,000,000 a day with a 10x peak, plan for about 2 cores on the seller engine alone. The desk's single-process server,
its in-memory sessions and one-machine SQLite stock are the first limits (see `docs/hosting.md`, `docs/limitations.md`): the
engine scales by running more processes, but stock shared across machines needs a networked database, which is a proposal.

## Not measured

Concurrent users on the desk, memory growth over days, behaviour under network failure, database lock contention beyond the
tested 100-buyer race, and model-API cost for the optional wording layer on a live account.
