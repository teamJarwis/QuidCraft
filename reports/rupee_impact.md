# Store profit in rupees

> Build v6.6 · seller `my_seller.py` SHA-256 `db72ca59f7c34c1f` · generated 2026-12-16

`python research/rupee_impact.py`. Official buyers, exactly as `evaluate.py` plays them; profit = (agreed price - cost in `store.csv`) x quantity, summed over closed deals.

| Run | Seller | Negotiations | Deals | Deadlocks | Store profit | Per 1,000 negotiations | Per deal |
|---|---|---:|---:|---:|---:|---:|---:|
| Official run (seed 0) | Official baseline | 210 | 159 | 21 | ₹206,739 | ₹984,471 | ₹1,300 |
| Official run (seed 0) | QuidCraft | 210 | 162 | 0 | ₹228,619 | ₹1,088,662 | ₹1,411 |
| | **Difference** | | | | **+10.6%** | **+₹104,191** | |
| Seeds 0-19 | Official baseline | 4,200 | 3,041 | 457 | ₹4,190,523 | ₹997,744 | ₹1,378 |
| Seeds 0-19 | QuidCraft | 4,200 | 3,083 | 2 | ₹4,694,089 | ₹1,117,640 | ₹1,523 |
| | **Difference** | | | | **+12.0%** | **+₹119,896** | |

Limits: these are the kit's simulated buyers and the kit's catalogue, not a real store's shoppers.
