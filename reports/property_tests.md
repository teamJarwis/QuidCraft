# Property-based invariant test

> Build v6.6 · seller `my_seller.py` SHA-256 `db72ca59f7c34c1f` · generated 2026-12-16

Random, partly malformed buyer messages (NaN, infinity, text and negative numbers, unknown or repeated products, oversized and Unicode text, injection text, wrong types) played against `my_seller.py`. After every seller reply: no exception; reply type valid; every offer passes the official checker and a second checker written from `policy.json`; every accept is for a bid that passes both. This is a test of many cases, not a proof.

* Negotiations generated: 3000 (seeds 700000 to 702999, up to 11 buyer messages each)
* Failures: 0
* Runtime: 16.6 s
* Saved counterexamples replayed by `tests/test_invariants_property.py`: 33

