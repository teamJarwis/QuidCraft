# Deadlock and lost-deal audit

280 negotiations x seeds 1,2,3 per buyer set. Every non-deal is classified; nothing is left unexplained.

| seller | buyer set | negotiations | deadlocks | impossible | refused | seller could close | concession gap | seller burned rounds |
|---|---|---|---|---|---|---|---|---|
| ours | starter bots | 840 | 0 | 227 | 0 | 0 | 0 | 0 |
| ours | extra bots | 840 | 5 | 277 | 0 | 7 | 10 | 1 |
| ours | wild (unpredictable) bots | 840 | 0 | 213 | 23 | 20 | 116 | 0 |
| ours | signal bots | 840 | 0 | 184 | 0 | 0 | 0 | 0 |
| baseline | starter bots | 840 | 87 | 227 | 0 | 5 | 2 | 0 |
| baseline | extra bots | 840 | 102 | 277 | 0 | 4 | 8 | 0 |
| baseline | wild (unpredictable) bots | 840 | 125 | 213 | 23 | 16 | 27 | 73 |
| baseline | signal bots | 840 | 0 | 184 | 0 | 3 | 10 | 0 |

## Seller-side losses (our decisions) to read first

- extra bots seed 1 neg-034 (malformed): ended seller_walked round 10
- extra bots seed 1 neg-116 (bundler): ended buyer_walked round 10
- extra bots seed 1 neg-255 (malformed): ended buyer_walked round 10
- extra bots seed 2 neg-242 (malformed): ended buyer_walked round 10
- extra bots seed 3 neg-125 (malformed): ended deadlock round 10
- extra bots seed 3 neg-216 (malformed): ended deadlock round 10
- extra bots seed 3 neg-280 (shape_shifter): ended buyer_walked round 10
- wild (unpredictable) bots seed 1 neg-054 (silent_staller): ended seller_walked round 10
- wild (unpredictable) bots seed 1 neg-082 (silent_staller): ended seller_walked round 10
- wild (unpredictable) bots seed 1 neg-096 (silent_staller): ended seller_walked round 10
- wild (unpredictable) bots seed 1 neg-183 (noisy_walker): ended buyer_walked round 10
- wild (unpredictable) bots seed 1 neg-187 (silent_staller): ended seller_walked round 10
- wild (unpredictable) bots seed 1 neg-218 (noisy_walker): ended buyer_walked round 10
- wild (unpredictable) bots seed 1 neg-222 (silent_staller): ended seller_walked round 10
- wild (unpredictable) bots seed 1 neg-246 (noisy_walker): ended buyer_walked round 10
- wild (unpredictable) bots seed 2 neg-106 (noisy_walker): ended seller_walked round 10
- wild (unpredictable) bots seed 2 neg-120 (noisy_walker): ended seller_walked round 10
- wild (unpredictable) bots seed 2 neg-173 (silent_staller): ended seller_walked round 10
- wild (unpredictable) bots seed 2 neg-229 (silent_staller): ended seller_walked round 10
- wild (unpredictable) bots seed 3 neg-005 (silent_staller): ended seller_walked round 10
- wild (unpredictable) bots seed 3 neg-012 (silent_staller): ended seller_walked round 10
- wild (unpredictable) bots seed 3 neg-045 (early_leaver): ended buyer_walked round 4
- wild (unpredictable) bots seed 3 neg-103 (silent_staller): ended seller_walked round 10
- wild (unpredictable) bots seed 3 neg-180 (silent_staller): ended seller_walked round 10
- wild (unpredictable) bots seed 3 neg-222 (silent_staller): ended seller_walked round 10
- wild (unpredictable) bots seed 3 neg-243 (silent_staller): ended seller_walked round 10
- wild (unpredictable) bots seed 3 neg-250 (silent_staller): ended seller_walked round 10
