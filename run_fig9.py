"""Uncertainty analysis of Section 4.3.4 (Fig. 9): 80 runs of Scenario #1.

    python run_fig9.py                     simulate the 80 samples in fig9_samples.csv and check the results
    python run_fig9.py --generate new.csv  draw the samples again (requires SciPy)
    python run_fig9.py --plot fig9.png     draw Fig. 9 (requires Matplotlib)

Seven parameters are drawn by Latin Hypercube sampling (seed 42), uniform within 20% of the base
value. The productive time and the work batch size have no effect in this configuration.
Keep this file in the same folder as run_samples.py.
"""
import argparse
import csv
from pathlib import Path

import numpy as np

from run_samples import DT, SCENARIOS, breaking_point, simulate

BASE = dict(annual_growth_rate=7.79, nominal_enhancive_productivity=5.68, planning_productivity=4.2,
            productive_time=0.6, work_batch_size=45.0, allocation_adjustment_time=4.0,
            time_to_discover=6.0)
PANELS = (("library", "Production library", "FP"),
          ("productivity", "Current enhancive productivity", "FP per person-month"),
          ("debt_to_asset", "Relative debt to asset", "Ratio"),
          ("principal", "Technical debt principal", "Person-months"),
          ("suitability", "Functional suitability", "Ratio"),
          ("interest_to_principal", "Interest-to-principal ratio", "Ratio"))


def draw(runs=80, seed=42):
    from scipy.stats import qmc
    u = qmc.LatinHypercube(d=len(BASE), seed=seed).random(runs)
    return {k: b * (0.8 + 0.4 * u[:, j]) for j, (k, b) in enumerate(BASE.items())}


def run(x):
    out = simulate(SCENARIOS["s1"], {k: x[k] for k in ("nominal_enhancive_productivity",
                   "allocation_adjustment_time", "time_to_discover")},
                   growth=x["annual_growth_rate"], planning=x["planning_productivity"])
    last = int(120 / DT) + 1
    y = {k: out[k][:last] for k in ("library", "principal", "productivity", "suitability")}
    y["interest_to_principal"] = out["ii"][:last] / y["principal"]
    y["debt_to_asset"] = (y["principal"] + out["ii"][:last]) / (y["library"] / x["nominal_enhancive_productivity"])
    return y, breaking_point(out, "ii")


def plot(y, base, months, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size": 7, "axes.titlesize": 8})
    t = np.arange(121)
    q = (t / DT).astype(int)
    fig, axes = plt.subplots(2, 3, figsize=(7.4, 4.3))
    for ax, (k, title, unit) in zip(axes.ravel(), PANELS):
        p = np.percentile(y[k][q], [5, 25, 50, 75, 95], axis=1)
        ax.fill_between(t, p[0], p[4], color="#257de0", alpha=0.15, lw=0, label="5\u201395%")
        ax.fill_between(t, p[1], p[3], color="#257de0", alpha=0.28, lw=0, label="25\u201375%")
        ax.plot(t, p[2], color="#257de0", label="Median")
        ax.plot(t, base[k][q, 0], color="#f47230", ls="--", lw=1.3, label="Baseline")
        ax.set(title=title, xlabel="Time (months)", ylabel=unit, xlim=(0, 120), xticks=range(0, 121, 24))
        if k == "interest_to_principal":
            ax.axvspan(months.min(), months.max(), color="#bbbbbb", alpha=0.45, lw=0)
            ax.axhline(1, color="#555555", ls=":", lw=0.9)
    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.tight_layout()
    fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.5, 0), ncol=4, frameon=False)
    fig.savefig(path, dpi=300, bbox_inches="tight")


def main():
    here = Path(__file__).resolve().parent
    ap = argparse.ArgumentParser(description="Uncertainty analysis of Section 4.3.4 (Fig. 9)")
    ap.add_argument("--samples", type=Path, default=here / "fig9_samples.csv")
    ap.add_argument("--generate", type=Path, help="draw the samples again and save them to this CSV file")
    ap.add_argument("--plot", type=Path, help="save Fig. 9 to this file")
    args = ap.parse_args()
    results = ["breaking_point"] + [k for k, _, _ in PANELS]
    if args.generate:
        rows, x = None, draw()
    else:
        with open(args.samples, newline="") as f:
            rows = list(csv.DictReader(f))
        x = {k: np.array([float(r[k]) for r in rows]) for k in BASE}
    y, months = run(x)
    table = {"breaking_point": months, **{k: v[-1] for k, v in y.items()}}
    print(f"{len(months)} runs. Breaking point between months {months.min():.1f} and {months.max():.1f}")
    for k in results[1:]:
        lo, mid, hi = np.percentile(table[k], [5, 50, 95])
        print(f"  {k:24s}month 120: median {mid:9.3f}   5th to 95th percentile {lo:9.3f} to {hi:9.3f}")
    if rows:
        same = all(np.allclose([float(r[k]) for r in rows], table[k], atol=1e-3) for k in results)
        print("Results equal to the values stored in the file:", "yes" if same else "NO")
    else:
        with open(args.generate, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["sample"] + list(BASE) + results)
            for i in range(len(months)):
                w.writerow([i + 1] + [repr(float(x[k][i])) for k in BASE] + [f"{table[k][i]:.4f}" for k in results])
        print("Saved", args.generate)
    if args.plot:
        plot(y, run({k: np.array([v]) for k, v in BASE.items()})[0], months, args.plot)
        print("Saved", args.plot)


if __name__ == "__main__":
    main()
