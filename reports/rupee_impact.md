# Store profit in rupees

`python research/rupee_impact.py`. Official buyers, exactly as `evaluate.py` plays them; profit = (agreed price - cost in `store.csv`) x quantity, summed over closed deals.

| Run | Seller | Negotiations | Deals | Deadlocks | Store profit | Per 1,000 negotiations | Per deal |
|---|---|---:|---:|---:|---:|---:|---:|
| Official run (seed 0) | Official baseline | 210 | 159 | 21 | ₹206,739 | ₹984,471 | ₹1,300 |
| Official run (seed 0) | QuidCraft | 210 | 162 | 0 | ₹228,506 | ₹1,088,124 | ₹1,411 |
| | **Difference** | | | | **+10.5%** | **+₹103,653** | |
| Seeds 0-19 | Official baseline | 4,200 | 3,041 | 457 | ₹4,190,523 | ₹997,744 | ₹1,378 |
| Seeds 0-19 | QuidCraft | 4,200 | 3,083 | 2 | ₹4,683,846 | ₹1,115,201 | ₹1,519 |
| | **Difference** | | | | **+11.8%** | **+₹117,457** | |

Limits: these are the kit's simulated buyers and the kit's catalogue, not a real store's shoppers.
