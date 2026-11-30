"""Sweep my_seller CONFIG on two pools: the official practice buyers (tune seeds 0-5) and the extra buyers in
my_buyers.py with other deadlines and styles (seeds 0-3), to see the trade-off between them.
Run: python sweep_ceiling.py key=v1,v2 [key=...]"""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _d in ("app", "research", "llm", "bots", ""):
    if str(_ROOT / _d) not in _sys.path:
        _sys.path.insert(0, str(_ROOT / _d))
_os.chdir(_ROOT)
import itertools, sys
from gap_analysis import analyse
import my_seller

def both(cfg, off=range(6), cus=range(4)):
    return analyse("my_seller.py", off, cfg, "official")["ALL"][1], analyse("my_seller.py", cus, cfg, "custom")["ALL"][1]

if __name__ == "__main__":
    grid = {}
    for arg in sys.argv[1:]:
        k, v = arg.split("=")
        grid[k] = [float(x) if "." in x else int(x) for x in v.split(",")]
    keys = list(grid)
    for combo in itertools.product(*[grid[k] for k in keys]):
        cfg = dict(my_seller.CONFIG, **dict(zip(keys, combo)))
        o, c = both(cfg)
        print(" ".join(f"{k}={v}" for k, v in zip(keys, combo)), f"official={o:.2f} custom={c:.2f} sum={o + c:.2f}", flush=True)
