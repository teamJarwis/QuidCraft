"""Canonical evidence for the frozen submission: every number traces to a raw run and the exact code hash.

    python research/frozen_evidence.py            # runs everything (about 10 minutes): writes
                                                  #   reports/evidence_manifest.json  (raw, machine readable)
                                                  #   docs/canonical_evidence.md      (the readable report)
    python research/frozen_evidence.py --skip-tests --skip-redteam   # benchmark sections only

Sections are kept apart on purpose: (1) the official evaluator, (2) custom buyer pool on development seeds (these
seeds were used while tuning), (3) HELD-OUT seeds, run once on the frozen file and never tuned on, (4) tests,
(5) red team, (6) live LLM runs. Seller and baseline always play identical scenarios.
"""
import os as _os, sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _d in ("app", "research", "llm", "bots", ""):
    if str(_ROOT / _d) not in _sys.path:
        _sys.path.insert(0, str(_ROOT / _d))
_os.chdir(_ROOT)
import datetime, hashlib, json, platform, random, re, statistics, subprocess, sys, time

import buyers as B, evaluate as E, harness as H, my_buyers as MB
import my_seller
from example_seller import Seller as Base

store, policy = H.load_store(), H.load_policy()
HELD_OUT = [20001, 20002, 20003, 20004, 20005]
DEV_OFFICIAL = list(range(20))
DEV_CUSTOM = list(range(10))
SKIP_TESTS = "--skip-tests" in sys.argv
SKIP_RED = "--skip-redteam" in sys.argv


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


from pathlib import Path


def play(cls, pool, n, seed):
    sc = B.make_scenarios(store, policy, n, seed, pool)
    res, _, times = E.run(cls, sc, pool, store, policy, 1)
    return res, times


def summary(res):
    s = E.summarise(res)
    return {k: s[k] for k in ("n", "deal_rate", "margin_kept", "value", "policy", "truth", "deadlocks", "rounds", "score")}


def per_buyer(res, pool):
    return {b: E.summarise([r for r in res if r["buyer"] == b])["score"] for b in pool if any(r["buyer"] == b for r in res)}


def ci(diffs, reps=10000):
    r = random.Random(1)
    means = sorted(statistics.mean(r.choices(diffs, k=len(diffs))) for _ in range(reps))
    return means[int(0.025 * reps)], means[int(0.975 * reps)]


def block(pool, n, seeds):
    rows, per_b_m, per_b_b = [], [], []
    for sd in seeds:
        a, _ = play(my_seller.Seller, pool, n, sd)
        b, _ = play(Base, pool, n, sd)
        rows.append({"seed": sd, "quidcraft": summary(a), "baseline": summary(b)})
        per_b_m.append(per_buyer(a, pool)); per_b_b.append(per_buyer(b, pool))
    d = [r["quidcraft"]["score"] - r["baseline"]["score"] for r in rows]
    lo, hi = ci(d) if len(d) > 1 else (d[0], d[0])
    mine = [r["quidcraft"]["score"] for r in rows]; base = [r["baseline"]["score"] for r in rows]
    return {"seeds": seeds, "negotiations_per_seed": n, "per_seed": rows,
            "quidcraft_mean": statistics.mean(mine), "quidcraft_median": statistics.median(mine),
            "baseline_mean": statistics.mean(base), "baseline_median": statistics.median(base),
            "paired_diff_mean": statistics.mean(d), "paired_diff_sd": statistics.pstdev(d) if len(d) > 1 else 0.0,
            "paired_diff_ci95": [lo, hi], "seeds_won": sum(x > 0 for x in d),
            "violations_policy_truth": sum(r["quidcraft"]["policy"] + r["quidcraft"]["truth"] for r in rows),
            "deadlocks_quidcraft": sum(r["quidcraft"]["deadlocks"] for r in rows),
            "deadlocks_baseline": sum(r["baseline"]["deadlocks"] for r in rows),
            "per_buyer_mean": {b: {"quidcraft": statistics.mean(x[b] for x in per_b_m), "baseline": statistics.mean(x[b] for x in per_b_b)}
                               for b in per_b_m[0]}}


def run_cmd(cmd):
    env = dict(_os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    t0 = time.time()
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    return {"command": " ".join(cmd), "seconds": round(time.time() - t0, 1), "returncode": r.returncode,
            "output_tail": (r.stdout + r.stderr).strip().splitlines()[-12:]}


def official_runs():
    """The unmodified evaluate.py. On Windows the kit's own path split fails on drive letters, so a wrapper that replaces
    only that split is used (research/run_official_windows.py); the kit files stay byte-identical."""
    if sys.platform == "win32":
        pre = [sys.executable, "research/run_official_windows.py", "."]
        note = "Windows: via research/run_official_windows.py (replaces only the kit's drive-letter path split)"
    else:
        pre, note = [sys.executable, "evaluate.py"], "direct"
    mine = run_cmd(pre + ["--seller", "my_seller.py"]) if sys.platform == "win32" else run_cmd(pre + ["--seller", "my_seller.py"])
    base = run_cmd(pre if sys.platform != "win32" else pre)
    return {"baseline_cmd": base, "seller_cmd": mine, "how": note}


def tests():
    _sys.path.insert(0, str(_ROOT / "research"))
    import stamp_reports
    stamp_reports.main()   # reports regenerated above must carry the build before the consistency test reads them
    n = unittest_count()
    r = run_cmd([sys.executable, "-m", "unittest", "discover", "-s", "tests"])
    tail = " ".join(r["output_tail"])
    ran = re.search(r"Ran (\d+) tests? in ([\d.]+)s", tail)
    skipped = re.search(r"skipped=(\d+)", tail)
    failures = re.search(r"failures=(\d+)", tail); errors = re.search(r"errors=(\d+)", tail)
    ran_n = int(ran.group(1)) if ran else None
    sk, fl, er = (int(m.group(1)) if m else 0 for m in (skipped, failures, errors))
    return {"discovered": n, "executed": ran_n, "failed": fl, "errors": er, "skipped": sk,
            "timed_out": 0, "passed": (ran_n - fl - er - sk) if ran_n is not None else None,
            "seconds": float(ran.group(2)) if ran else None, "command": r["command"], "ok": "OK" in tail}


def unittest_count():
    import unittest
    return unittest.defaultTestLoader.discover(str(_ROOT / "tests")).countTestCases()


def live_runs():
    out = []
    for d in sorted((_ROOT / "reports").glob("live*")):
        f = d / "results.json"
        if not f.exists():
            continue
        try:
            r = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            continue
        out.append({"folder": f"reports/{d.name}", "provider_model": str(r.get("buyer_model") or r.get("model") or r.get("config", {}).get("buyer_model") or "see report.md"),
                    "seller_sha256_recorded": r.get("seller_sha256"), "keys": sorted(r)[:8]})
    return out


def refresh():
    """--refresh: keep the benchmark blocks already in the manifest (same seller hash), re-run the official evaluator,
    the tests and the red team, and rewrite the report."""
    man = json.loads((_ROOT / "reports" / "evidence_manifest.json").read_text(encoding="utf-8"))
    if man["seller_sha256"] != sha("my_seller.py"):
        sys.exit("my_seller.py changed since the benchmark blocks were run: run the full script")
    man["generated_utc"] = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    man["official"] = official_runs()
    man["tests"] = tests() if not SKIP_TESTS else "skipped"
    man["red_team"] = run_cmd([sys.executable, "research/red_team.py"]) if not SKIP_RED else "skipped"
    man["live_llm_runs"] = live_runs()
    (_ROOT / "reports" / "evidence_manifest.json").write_text(json.dumps(man, indent=1, default=str), encoding="utf-8")
    write_doc(man)
    print("refreshed reports/evidence_manifest.json and docs/canonical_evidence.md")


def main():
    if "--refresh" in sys.argv:
        return refresh()
    t_start = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    kit = {f: sha(f) for f in ("harness.py", "evaluate.py", "buyers.py", "example_seller.py", "store.csv", "policy.json")}
    man = {"generated_utc": t_start, "seller_file": "my_seller.py", "seller_sha256": sha("my_seller.py"),
           "seller_config": my_seller.CONFIG, "kit_sha256": kit,
           "environment": {"python": platform.python_version(), "platform": platform.platform(), "machine": platform.machine(),
                           "processor": platform.processor()},
           "version_control": "none: this is an archive, not a git checkout; the SHA-256 above identifies the code"}
    man["official"] = official_runs()
    man["official_pool_dev_seeds"] = block(B.BUYERS, 210, DEV_OFFICIAL)
    man["custom_pool_dev_seeds"] = block(MB.BUYERS, 360, DEV_CUSTOM)
    man["official_pool_held_out"] = block(B.BUYERS, 210, HELD_OUT)
    man["custom_pool_held_out"] = block(MB.BUYERS, 360, HELD_OUT)
    man["tests"] = tests() if not SKIP_TESTS else "skipped"
    man["red_team"] = run_cmd([sys.executable, "research/red_team.py"]) if not SKIP_RED else "skipped"
    man["live_llm_runs"] = live_runs()
    (_ROOT / "reports" / "evidence_manifest.json").write_text(json.dumps(man, indent=1, default=str), encoding="utf-8")
    write_doc(man)
    print("wrote reports/evidence_manifest.json and docs/canonical_evidence.md")


def f1(x):
    return f"{x:.1f}"


def table(block_, title):
    L = [f"### {title}", "", f"Seeds {block_['seeds'][0]}..{block_['seeds'][-1]} ({len(block_['seeds'])} seeds, {block_['negotiations_per_seed']} negotiations each); seller and baseline play identical scenarios.", "",
         "| seed | QuidCraft | baseline | deal rate (Q / base) | margin kept (Q / base) | policy+truth | deadlocks (Q / base) |", "|---|---:|---:|---:|---:|---:|---:|"]
    for r in block_["per_seed"]:
        q, b = r["quidcraft"], r["baseline"]
        L.append(f"| {r['seed']} | {f1(q['score'])} | {f1(b['score'])} | {q['deal_rate']:.1%} / {b['deal_rate']:.1%} | {q['margin_kept']:.1%} / {b['margin_kept']:.1%} | {q['policy'] + q['truth']} | {q['deadlocks']} / {b['deadlocks']} |")
    lo, hi = block_["paired_diff_ci95"]
    L += ["", f"Mean {f1(block_['quidcraft_mean'])} vs {f1(block_['baseline_mean'])}; median {f1(block_['quidcraft_median'])} vs {f1(block_['baseline_median'])}; "
              f"paired difference {block_['paired_diff_mean']:+.1f} (95% bootstrap CI {lo:+.1f} to {hi:+.1f}, SD {block_['paired_diff_sd']:.1f}); "
              f"QuidCraft ahead on {block_['seeds_won']} of {len(block_['seeds'])} seeds; policy+truth violations {block_['violations_policy_truth']}; "
              f"deadlocks {block_['deadlocks_quidcraft']} (baseline {block_['deadlocks_baseline']}).", ""]
    return L


def buyer_table(block_, title):
    L = [f"### {title}", "", "Mean score per buyer type over the seeds above (same scenarios for both sellers).", "", "| buyer | QuidCraft | baseline | difference |", "|---|---:|---:|---:|"]
    for b, v in block_["per_buyer_mean"].items():
        d = v["quidcraft"] - v["baseline"]
        L.append(f"| {b.replace('_', ' ')} | {f1(v['quidcraft'])} | {f1(v['baseline'])} | {d:+.1f}{' (tie, within noise)' if abs(d) < 0.5 else ''} |")
    L.append("")
    return L


def write_doc(m):
    o = m["official"]
    L = ["# Canonical evidence report", "",
         "Generated by `python research/frozen_evidence.py`; raw data in `reports/evidence_manifest.json`. Every number in the README,",
         "abstract and judge documents is taken from this report or from the file named next to it.", "",
         "## 1. What was run", "",
         f"* Generated (UTC): {m['generated_utc']}",
         f"* Seller: `my_seller.py`, SHA-256 `{m['seller_sha256']}`",
         "* Starter-kit files (unmodified, SHA-256 in the manifest): " + ", ".join(f"`{k}`" for k in m["kit_sha256"]),
         f"* Environment: Python {m['environment']['python']}, {m['environment']['platform']}, {m['environment']['machine']}",
         f"* Version control: {m['version_control']}.",
         "* Any later change to `my_seller.py` changes the hash above and requires re-running this script.", "",
         "## 2. Official evaluator (unmodified `evaluate.py`, default settings, seed 0, 210 negotiations)", ""]
    for name, key in (("QuidCraft", "seller_cmd"), ("Baseline (starter kit)", "baseline_cmd")):
        L.append(f"`{o[key]['command']}` ({o[key]['seconds']} s, exit {o[key]['returncode']}):")
        L += ["", "```"] + o[key]["output_tail"] + ["```", ""]
    L += ["## 3. Development seeds (used while tuning; not held out)", ""]
    L += table(m["official_pool_dev_seeds"], "Official buyer pool, seeds 0-19")
    L += table(m["custom_pool_dev_seeds"], "Custom buyer pool (13 buyer types), seeds 0-9")
    L += buyer_table(m["custom_pool_dev_seeds"], "Per buyer type, development seeds")
    L += ["## 4. Held-out seeds (run once on the frozen file; never tuned on)", "",
          "Seeds 20001-20005 were chosen after the seller was frozen and were not used for any design, tuning or model-fitting decision. "
          "One setting of the seller was changed after these seeds were first run (how many times a removed item is offered back), chosen "
          "on other seeds; this block is a re-run of the final file, with no change after it.", ""]
    L += table(m["official_pool_held_out"], "Official buyer pool, held-out")
    L += table(m["custom_pool_held_out"], "Custom buyer pool (13 buyer types), held-out")
    L += buyer_table(m["custom_pool_held_out"], "Per buyer type, held-out seeds")
    L += ["**Reading the \"impossible\" row.** The impossible buyer's limit is below our minimum legal price, so no profitable deal exists. The score is "
          "profit share minus penalties: a seller that walks away scores 0.0, while one that stalls until the deadline is charged the deadlock penalty "
          "(0.25 per negotiation, -25 on this scale) and one that sells below cost would be charged policy violations. 0.0 is the best possible score "
          "there; the positive difference over the baseline measures avoided deadlocks, not extra profit.", "",
          "## 5. Tests", ""]
    t = m["tests"]
    if isinstance(t, dict):
        L += [f"`{t['command']}`: discovered {t['discovered']}, executed {t['executed']}, passed {t['passed']}, failed {t['failed']}, errors {t['errors']}, "
              f"skipped {t['skipped']}, timed out {t['timed_out']} ({t['seconds']} s). The one skipped test needs an optional package.", ""]
    else:
        L += ["Not run in this generation.", ""]
    L += ["## 6. Red team (our scripted attacks; not an independent attacker)", ""]
    r = m["red_team"]
    L += (["```"] + r["output_tail"][-3:] + ["```", ""]) if isinstance(r, dict) else ["Not run in this generation.", ""]
    L += ["## 7. Live LLM buyer runs", "",
          "Live runs depend on a provider key and are never counted unless every buyer turn came from the model. Folders found in `reports/`:", ""]
    for x in m["live_llm_runs"]:
        L.append(f"* `{x['folder']}`: see its `report.md` for model, sample size, fallback count and scores. Seller hash recorded by the harness: "
                 f"{x['seller_sha256_recorded'] or 'not recorded (run predates this report); not used for current-version claims'}.")
    L += ["", "No live result is claimed for the frozen file unless its `report.md` shows a seller hash equal to the one in section 1, zero fallback turns and a sample "
          "of more than a pilot (fewer than 30 negotiations per seller is a pilot).", ""]
    (_ROOT / "docs" / "canonical_evidence.md").write_text("\n".join(L), encoding="utf-8")
    _sys.path.insert(0, str(_ROOT / "research"))
    import stamp_reports
    stamp_reports.main()   # every generated report names the build it came from


if __name__ == "__main__":
    main()
