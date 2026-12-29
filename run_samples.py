"""Decision test of Section 5.4: 1,000 samples applied to both maintenance policies.

Paper: Can the Technical Debt Breaking Point Mislead Maintenance Decisions?
       A System Dynamics Investigation

The script is a Python version of the Vensim model TechDebt-SD, with the features that
the paper switches off left out. It reads the sampled parameters from samples_1000.csv,
simulates both scenarios for 240 months, prints the figures reported in the paper, and
compares every result with the values stored in the file.

    python run_samples.py                       reproduce the paper
    python run_samples.py --growth 11           use another annual growth rate (%)
    python run_samples.py --planning 5.68       use another planning productivity
    python run_samples.py --productivity 12     use another nominal enhancive productivity
    python run_samples.py --web                 use the web software profile (Table 3)
    python run_samples.py --development-loss 70 keep 70% of the productivity loss in development
    python run_samples.py --removal-loss 40     keep 40% of the productivity loss in violation removal
    python run_samples.py --current-principal   value the principal at the current productivity
    python run_samples.py --balanced            also compare the balanced policy with Scenario #1
    python run_samples.py --losses-map map.csv  rebuild productivity_losses.csv (143 combinations)
    python run_samples.py --output new.csv      save the results

Requires Python 3.8 or later and NumPy.
"""
import argparse
import csv
from pathlib import Path

import numpy as np

DT = 0.0625                      # months (Euler integration)
MONTHS = 240
HORIZONS = (120, 240)
SCENARIOS = {                    # weights: enhancive, corrective, groomative
    "s1": (0.8, 0.1, 0.1),
    "s2": (0.1, 0.1, 0.8),
}
BALANCED = (0.45, 0.10, 0.45)
DEFINITIONS = ("i", "ii", "iii")

# Base values. Names that end in _x are multipliers of a base value or lookup function.
BASE = dict(
    nominal_enhancive_productivity=5.68,        # FP per person-month
    nominal_corrective_removal=20 / 0.36,       # violations per person-month
    nominal_groomative_removal=20 / 0.54,       # violations per person-month
    growth_rate_x=1.0,                          # times the annual growth rate
    time_to_check=0.5,                          # months
    time_to_discover=6.0,                       # months
    bad_fix_rate=0.12,
    allocation_adjustment_time=4.0,             # months
    suitability_adjustment_time=12.0,           # months
    development_loss_x=1.0,                     # productivity loss in development
    removal_loss_x=1.0,                         # productivity loss in removal
    development_loss_exponent=1.0,
    violation_potential_x=1.0,
    undetected_share_x=1.0,
    delivered_defects_x=1.0,
    requirement_creep_x=1.0,
    team_size=2.0,                              # people
    initial_violations_x=1.0,
)
INITIAL_LIBRARY = 1000.0         # FP
INITIAL_BACKLOG = 200.0          # FP

# Lookup functions: production library (FP) or violation density -> value
SIZE = [0, 75, 100, 1000, 1e4, 1e5]
DELIVERED_DEFECTS = (SIZE, [0, 0.15, 0.39, 0.55, 0.83, 1.46])
DETECTION = (SIZE, [1, 1, 0.92, 0.85, 0.81, 0.65])
POTENTIAL = ([0, 10, 50, 75, 100, 1000, 1e4, 1e5], [0, 0, 0.4, 1, 4, 5, 6, 7.25])
CREEP = ([0, 100, 1000, 1e4, 1e5], [0.063, 0.063, 0.168, 0.336, 0.504])
# Web software profile, from the same tables of Jones (2008). Points below 100 FP are kept, except
# for requirement creep. The values at 10,000 FP are kept for larger sizes.
WEB = dict(growth=11.0, productivity=12.0, lookups=dict(
    DELIVERED_DEFECTS=(SIZE, [0, 0.15, 0.52, 0.60, 1.01, 1.01]),
    DETECTION=(SIZE, [1, 1, 0.87, 0.87, 0.82, 0.82]),
    POTENTIAL=([0, 10, 50, 75, 100, 1000, 1e4, 1e5], [0, 0, 0.4, 1, 4, 4.6, 5.6, 5.6]),
    CREEP=([0, 100, 1000, 1e4, 1e5], [0.03, 0.03, 0.12, 0.22, 0.22]),
))
SIZE_EFFECT = ([0, 50, 75, 100], [0, 0.5, 0.75, 1])
DEVELOPMENT = ([0, 2, 3, 4], [1, 0.33, 0.1, 0])
REMOVAL = ([0, 2], [1, 0.33])


def lookup(x, table):
    return np.interp(x, *table)


def simulate(weights, sampled=None, growth=7.79, planning=4.2, development_loss=1.0, removal_loss_kept=1.0,
             current_principal=False):
    """Simulate one policy. Returns time series with one column per sample.

    The density of maintainability violations slows development and both types of removal.
    development_loss and removal_loss_kept scale the productivity losses in development and in
    violation removal (1 = as in the paper). No loss exceeds 98%, so productivity stays positive.
    The principal uses the nominal productivity, or the current one if current_principal is True.
    """
    p = {**BASE, **(sampled or {})}
    n = max(np.size(v) for v in p.values())
    p = {k: np.broadcast_to(np.asarray(v, float), (n,)) for k, v in p.items()}
    # Rows of the violation arrays: 0 = corrective (reliability), 1 = groomative (maintainability)
    nominal = np.array([p["nominal_corrective_removal"], p["nominal_groomative_removal"]])

    library = np.full(n, INITIAL_LIBRARY)
    backlog = np.full(n, INITIAL_BACKLOG)
    sprint = np.zeros(n)
    unchecked = np.zeros(n)
    undiscovered = np.zeros((2, n))
    discovered = np.zeros((2, n))
    released = np.vstack([lookup(library, DELIVERED_DEFECTS) * library
                          * p["delivered_defects_x"] * p["initial_violations_x"]] * 2)
    fraction = np.full((3, n), 1 / 3)
    delay = p["suitability_adjustment_time"] * library / (library + backlog)
    extra_enhancive, extra_corrective = np.zeros(n), np.zeros(n)
    extra_groomative, full_groomative = np.zeros(n), np.zeros(n)

    steps = int(round(MONTHS / DT))
    names = ("library", "principal", "enhancive", "i", "ii", "iii", "productivity", "suitability")
    out = {k: np.empty((steps + 1, n)) for k in names}
    for q in range(steps + 1):
        total = discovered + released + undiscovered
        density = total / library
        loss = np.clip(p["development_loss_x"] * (1 - lookup(density[1], DEVELOPMENT))
                       ** p["development_loss_exponent"], 0, 0.98)
        loss = np.minimum(loss * development_loss, 0.98)
        removal_loss = np.clip(p["removal_loss_x"] * (1 - lookup(density[1], REMOVAL)), 0, 0.98)
        removal_loss = np.minimum(removal_loss * removal_loss_kept, 0.98)
        productivity = p["nominal_enhancive_productivity"] * (1 - loss * lookup(library, SIZE_EFFECT))
        removal_productivity = nominal * (1 - removal_loss)

        out["library"][q] = library
        out["principal"][q] = total[1] / (removal_productivity[1] if current_principal else nominal[1])
        out["enhancive"][q] = extra_enhancive
        out["i"][q] = extra_enhancive + extra_corrective
        out["ii"][q] = extra_enhancive + extra_corrective + extra_groomative
        out["iii"][q] = extra_enhancive + extra_corrective + full_groomative
        suitability = library / (unchecked + library + backlog + sprint)
        out["productivity"][q] = productivity
        out["suitability"][q] = suitability
        if q == steps:
            break

        # Flows
        attractiveness = delay / p["suitability_adjustment_time"]
        new_requirements = library * growth / 1200 * p["growth_rate_x"] * attractiveness
        creep = np.clip(lookup(library, CREEP) * p["requirement_creep_x"], 0, 1)
        checked = unchecked / p["time_to_check"]
        developed = np.minimum(productivity * p["team_size"] * fraction[0], sprint / DT)
        removed = np.minimum(discovered / DT, removal_productivity * p["team_size"] * fraction[1:])
        detection = np.clip(1 - (1 - lookup(library, DETECTION)) * p["undetected_share_x"], 0, 1)
        generated = (lookup(library, POTENTIAL) * p["violation_potential_x"] * developed
                     + removed * p["bad_fix_rate"])
        early = undiscovered * detection / p["time_to_check"]
        release = undiscovered * (1 - detection) / p["time_to_check"]
        late = released / p["time_to_discover"]
        to_sprint = backlog / DT + new_requirements
        need = np.array([sprint / planning * weights[0],
                         discovered[0] / nominal[0] * weights[1],
                         discovered[1] / nominal[1] * weights[2]])
        need_sum = need.sum(0)
        target = np.where(need_sum > 0, need / np.where(need_sum > 0, need_sum, 1), 0)

        # Interest
        effort = removed / removal_productivity
        extra = effort - removed / nominal
        extra_enhancive += DT * (developed / productivity - developed / p["nominal_enhancive_productivity"])
        extra_corrective += DT * extra[0]
        extra_groomative += DT * extra[1]
        full_groomative += DT * effort[1]

        # Stocks
        delay = delay + DT * (suitability - attractiveness)
        backlog = backlog + DT * (new_requirements + checked * creep - to_sprint)
        sprint = sprint + DT * (to_sprint - developed)
        library = library + DT * checked * (1 - creep)
        unchecked = unchecked + DT * (developed - checked)
        undiscovered = undiscovered + DT * (generated - early - release)
        released = released + DT * (release - late)
        discovered = discovered + DT * (early - removed + late)
        fraction = fraction + DT * (target - fraction) / p["allocation_adjustment_time"]
    return out


def breaking_point(run, definition):
    """First month, after month 1, in which interest reaches the principal (inf if never)."""
    gap = run[definition] - run["principal"]
    start = int(1 / DT) + 1
    crossed = (gap[start:] >= 0) & (gap[start - 1:-1] < 0)
    q = crossed.argmax(0) + start
    col = np.arange(gap.shape[1])
    before, after = gap[q - 1, col], gap[q, col]
    with np.errstate(all="ignore"):
        month = (q - 1) * DT + DT * (-before / (after - before))
    return np.where(crossed.any(0), month, np.inf)


def run_all(samples, policies=SCENARIOS, **options):
    """Simulate the policies (both scenarios) for every sample and keep the values used in the paper."""
    n = len(next(iter(samples.values())))
    parts = []
    for a in range(0, n, 250):   # batches keep memory use low
        batch, res = {k: v[a:a + 250] for k, v in samples.items()}, {}
        for s, weights in policies.items():
            run = simulate(weights, batch, **options)
            for d in DEFINITIONS:
                res[f"{s}_breaking_point_{d}"] = breaking_point(run, d)
            for month in HORIZONS:
                q = int(round(month / DT))
                res[f"{s}_functionality_{month}"] = run["library"][q].copy()
                res[f"{s}_principal_{month}"] = run["principal"][q].copy()
                for d in DEFINITIONS:
                    res[f"{s}_interest_{d}_{month}"] = run[d][q].copy()
        parts.append(res)
    return {k: np.concatenate([r[k] for r in parts]) for k in parts[0]}


def order(res, d, month):
    """1 if Scenario #1 has the later breaking point, 2 if Scenario #2 does, 0 if undetermined."""
    a, b = (np.where(res[f"{s}_breaking_point_{d}"] <= month, res[f"{s}_breaking_point_{d}"], np.inf)
            for s in SCENARIOS)
    return np.where(np.isinf(a) & np.isinf(b), 0, np.where(a > b, 1, 2))


def share(count, total):
    return f"{count:g} of {total} ({count / total:.1%})" if total else "no samples to compare"


def report(res):
    """Print the decision test for two sets of samples: those that all three definitions can
    order (common), and those that each definition can order (own)."""
    for month in HORIZONS:
        later = {d: order(res, d, month) for d in DEFINITIONS}
        own = {d: later[d] > 0 for d in DEFINITIONS}
        common = np.all([own[d] for d in DEFINITIONS], axis=0)
        n = int(common.sum())
        f1, f2 = (res[f"{s}_functionality_{month}"] for s in SCENARIOS)
        p1, p2 = (res[f"{s}_principal_{month}"] for s in SCENARIOS)
        worse = {1: (f1 < f2) & (p1 > p2), 2: (f2 < f1) & (p2 > p1)}
        either = worse[1] | worse[2]
        print(f"\nMonth {month}: {n} samples ordered by all three definitions")
        for a, b in (("i", "ii"), ("ii", "iii")):
            print(f"  ({a}) and ({b}) give opposite orders: "
                  f"{share(int((later[a] != later[b])[common].sum()), n)}")
        print(f"  {'':22s}{'common samples':26s}samples ordered by the definition")
        for d in DEFINITIONS:
            wrong = np.where(later[d] == 1, worse[1], worse[2])
            print(f"  worse choice, {'(' + d + ')':8s}{share(int(wrong[common].sum()), n):26s}"
                  f"{share(int(wrong[own[d]].sum()), int(own[d].sum()))}")
        print(f"  worse at random       {share(either[common].sum() / 2, n):26s}"
              + "; ".join(f"({d}) {share(either[own[d]].sum() / 2, int(own[d].sum()))}" for d in DEFINITIONS))
        # Definition (i), by which policies reach the breaking point within the horizon
        r1, r2 = (res[f"{s}_breaking_point_i"] <= month for s in SCENARIOS)
        wrong = np.where(later["i"] == 1, worse[1], worse[2])
        for name, group in (("only Scenario #1", r1 & ~r2), ("only Scenario #2", r2 & ~r1), ("both", r1 & r2)):
            group = group & common
            if group.any():
                print(f"  (i) reached by {name}: {int(group.sum())} samples, worse choice {share(int(wrong[group].sum()), int(group.sum()))}, "
                      f"at random {share(either[group].sum() / 2, int(group.sum()))}")
        print(f"  Scenario #2 has the lower principal in {int((p2 < p1).sum())} samples and "
              f"more functionality in {int((f2 > f1).sum())}")


def report_balanced(res, samples, options):
    """Compare the balanced policy with Scenario #1 in the same samples."""
    bal = run_all(samples, {"bal": BALANCED}, **options)
    print("\nBalanced policy compared with Scenario #1")
    for month in HORIZONS:
        more = bal[f"bal_functionality_{month}"] > res[f"s1_functionality_{month}"]
        less = bal[f"bal_principal_{month}"] < res[f"s1_principal_{month}"]
        print(f"  month {month}: more functionality in {share(int(more.sum()), len(more))}, "
              f"lower principal in {share(int(less.sum()), len(less))}, both in {share(int((more & less).sum()), len(more))}")


MAP_DEVELOPMENT = [round(0.2 + 0.1 * i, 1) for i in range(11)]    # 20% to 120% of the loss
MAP_REMOVAL = [round(0.1 * i, 1) for i in range(13)]              # 0% to 120% of the loss
MAP_COLUMNS = ("development_loss_pct", "removal_loss_pct", "samples_compared", "reversed_i_ii", "reversed_i_iii",
               "worse_i", "worse_ii", "worse_iii", "better_on_both_compared",
               "s2_better_on_both", "s2_more_functionality", "s2_lower_principal", "worse_iii_all_samples")


def map_cell(samples, development, removal, **options):
    """Counts of the decision test at month 240 for one combination of productivity losses."""
    res = run_all(samples, development_loss=development, removal_loss_kept=removal, **options)
    later = {d: order(res, d, 240) for d in DEFINITIONS}
    valid = np.all([later[d] > 0 for d in DEFINITIONS], axis=0)
    more = res["s2_functionality_240"] > res["s1_functionality_240"]
    lower = res["s2_principal_240"] < res["s1_principal_240"]
    better2 = more & lower
    better1 = (res["s1_functionality_240"] > res["s2_functionality_240"]) & (
        res["s1_principal_240"] < res["s2_principal_240"])
    worse = {d: np.where(later[d] == 1, better2, better1) & (later[d] > 0) for d in DEFINITIONS}
    values = (round(100 * development), round(100 * removal), valid.sum(),
              ((later["i"] != later["ii"]) & valid).sum(), ((later["i"] != later["iii"]) & valid).sum(),
              *((worse[d] & valid).sum() for d in DEFINITIONS), ((better1 | better2) & valid).sum(),
              better2.sum(), more.sum(), lower.sum(), worse["iii"].sum())
    return dict(zip(MAP_COLUMNS, map(int, values)))


def write_map(cells, path):
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, MAP_COLUMNS)
        w.writeheader()
        w.writerows(sorted(cells, key=lambda c: (c["development_loss_pct"], c["removal_loss_pct"])))


def base_case(options):
    runs = {"Scenario #1": simulate(SCENARIOS["s1"], **options),
            "Balanced policy": simulate(BALANCED, **options),
            "Scenario #2": simulate(SCENARIOS["s2"], **options)}
    print("Base case                     functionality (FP)    principal (pm)    breaking point (month)")
    print("                                120      240         120     240       (i)    (ii)   (iii)")
    for name, r in runs.items():
        f = [r["library"][int(m / DT), 0] for m in HORIZONS]
        p = [r["principal"][int(m / DT), 0] for m in HORIZONS]
        b = [breaking_point(r, d)[0] for d in DEFINITIONS]
        print(f"  {name:26s}{f[0]:8.1f} {f[1]:8.1f}    {p[0]:8.1f}{p[1]:8.1f}  "
              f"{b[0]:8.1f}{b[1]:8.1f}{b[2]:8.1f}")


def main():
    here = Path(__file__).resolve().parent
    ap = argparse.ArgumentParser(description="Decision test with 1,000 samples (Section 5.4)")
    ap.add_argument("--samples", type=Path, default=here / "samples_1000.csv")
    ap.add_argument("--growth", type=float, help="annual growth rate, in %% (7.79, or 11 with --web)")
    ap.add_argument("--planning", type=float, default=4.2, help="planning productivity, FP per person-month (4.2)")
    ap.add_argument("--productivity", type=float,
                    help="nominal enhancive productivity, FP per person-month (5.68, or 12 with --web)")
    ap.add_argument("--web", action="store_true", help="use the web software profile")
    ap.add_argument("--development-loss", type=float, default=100.0,
                    help="productivity loss in development, in %% of the original (100)")
    ap.add_argument("--removal-loss", type=float, default=100.0,
                    help="productivity loss in violation removal, in %% of the original (100)")
    ap.add_argument("--current-principal", action="store_true",
                    help="value the principal at the current productivity instead of the nominal one")
    ap.add_argument("--balanced", action="store_true",
                    help="also compare the balanced policy with Scenario #1 in the same samples")
    ap.add_argument("--losses-map", type=Path,
                    help="run 143 combinations of the two losses and save the counts to this CSV file")
    ap.add_argument("--output", type=Path, help="save samples and results to this CSV file")
    args = ap.parse_args()
    if args.growth is None:
        args.growth = WEB["growth"] if args.web else 7.79
    if args.productivity is None:
        args.productivity = WEB["productivity"] if args.web else 5.68
    if args.web:
        globals().update(WEB["lookups"])
    options = dict(growth=args.growth, planning=args.planning, current_principal=args.current_principal)

    with open(args.samples, newline="") as f:
        rows = list(csv.DictReader(f))
    samples = {k: np.array([float(r[k]) for r in rows]) for k in BASE}
    if args.productivity != 5.68:        # the sampled variation around the base value is kept
        samples["nominal_enhancive_productivity"] *= args.productivity / 5.68
        BASE["nominal_enhancive_productivity"] = args.productivity

    if args.losses_map:
        cells = []
        for development in MAP_DEVELOPMENT:
            for removal in MAP_REMOVAL:
                cells.append(map_cell(samples, development, removal, **options))
            print(f"development loss {development:.0%} done", flush=True)
        write_map(cells, args.losses_map)
        print("Saved", args.losses_map)
        return

    options.update(development_loss=args.development_loss / 100, removal_loss_kept=args.removal_loss / 100)
    base_case(options)
    res = run_all(samples, **options)
    report(res)
    if args.balanced:
        report_balanced(res, samples, options)
    kept = list(res)
    original = (args.growth, args.planning, args.development_loss, args.removal_loss) == (7.79, 4.2, 100.0, 100.0)
    original = original and not (args.current_principal or args.web or args.productivity != 5.68)
    if original and all(k in rows[0] for k in kept):
        stored = {k: np.array([float(r[k]) if r[k] else np.inf for r in rows]) for k in kept}
        same = all(np.array_equal(np.isinf(stored[k]), np.isinf(res[k])) and
                   np.allclose(stored[k][~np.isinf(stored[k])], res[k][~np.isinf(res[k])], atol=1e-3)
                   for k in kept)
        print("\nResults equal to the values stored in the file:", "yes" if same else "NO")
    if args.output:
        with open(args.output, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["sample"] + list(BASE) + kept)
            for i in range(len(rows)):
                w.writerow([i + 1] + [repr(float(samples[k][i])) for k in BASE]
                           + ["" if np.isinf(res[k][i]) else f"{res[k][i]:.4f}" for k in kept])
        print("Saved", args.output)


if __name__ == "__main__":
    main()
