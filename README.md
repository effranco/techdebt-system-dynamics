# Can the Technical Debt Breaking Point Mislead Maintenance Decisions?

Replication material for the simulation model and the sensitivity analyses.

## Files

| File | Content |
|---|---|
| `techdebt_td_interest.mdl` | Vensim model, TechDebt-SD, version 0.5.0 |
| `run_samples.py` | Python version of the model and the decision test of Section 5.4 |
| `samples_1000.csv` | parameters and results of the 1,000 samples, for both scenarios |
| `run_fig9.py` | uncertainty analysis of Section 4.3.4 (Fig. 9) |
| `fig9_samples.csv` | parameters and results of the 80 runs of Fig. 9 |
| `productivity_losses.csv` | decision test in the 1,000 samples under 143 combinations of productivity losses (Fig. 25) |

Keep the scripts and the CSV files in the same folder. The scripts need Python 3.8 or later and NumPy. The results were produced with Python 3.10.12 and NumPy 2.2.6. SciPy (1.15.3) is needed only to draw the samples of Fig. 9 again, and Matplotlib (3.10.9) only to plot it.

| Command | What it does |
|---|---|
| `python run_samples.py` | reproduce the figures of the paper |
| `python run_samples.py --growth 11` | use another annual growth rate (%) |
| `python run_samples.py --planning 5.68` | use another planning productivity |
| `python run_samples.py --productivity 12` | use another nominal enhancive productivity |
| `python run_samples.py --web` | use the web software profile (Table 3) |
| `python run_samples.py --development-loss 70` | keep 70% of the productivity loss in development |
| `python run_samples.py --removal-loss 40` | keep 40% of the productivity loss in violation removal |
| `python run_samples.py --current-principal` | value the principal at current productivity |
| `python run_samples.py --balanced` | also compare the balanced policy with Scenario #1 |
| `python run_samples.py --losses-map map.csv` | rebuild productivity_losses.csv (about 10 minutes) |
| `python run_samples.py --output new.csv` | save the results |
| `python run_fig9.py` | reproduce the 80 runs of Fig. 9 |
| `python run_fig9.py --plot fig9.png` | draw Fig. 9 |

With no options, the script also checks that its results are equal to those stored in `samples_1000.csv`. It leaves out the features of the Vensim model that the paper switches off.

In `samples_1000.csv`, parameters that end in `_x` are multipliers of a base value or of a lookup function. The prefixes `s1` and `s2` identify the scenario, and the suffixes 120 and 240 the month. Functionality is in FP, principal and interest are in person-months, and breaking points are in months. An empty breaking point means that it was not reached in 240 months.

## Running the model

The model, TechDebt-SD, is in `techdebt_td_interest.mdl` (Vensim). The file opens with the settings of Scenario #1 and a 120-month horizon. The scenarios use these values:

| Variable | Scenario #1 | Scenario #2 |
|---|---|---|
| Initial enhancive maintenance attractiveness | 0.8 | 0.1 |
| Initial corrective maintenance attractiveness | 0.1 | 0.1 |
| Initial groomative maintenance attractiveness | 0.1 | 0.8 |
| Desired final time (months) | 120 or 240 | 120 or 240 |
| Switch dynamic schedule management | 0 | 0 |

Keep `Switch iteractice`, `Switch dynamic attractiveness management`, and `Switch dynamic HR management` at 0.

`Switch dynamic schedule management` must be 0. When it is 1, the run stops as soon as the library has grown by the size of the initial backlog (200 FP), before the final time.

The paper presents the principal and interest in Section 4.3.3, Quality measurement and goals evaluation. In the file, they are in a separate view, Technical debt.

Integration is Euler with a time step of 0.0625 month. The subscript `preventive` in the file corresponds to groomative maintenance in the paper.

## Interest

Interest is the extra effort caused by lost productivity, compared with nominal productivity, in enhancive, corrective, and groomative maintenance. The density of groomative violations slows all three. The principal is the effort needed to remove the groomative violations at nominal productivity.

## Breaking point

The breaking point is the first month, after month 1, in which accumulated interest reaches or exceeds the principal. If a single removal makes interest jump above the principal, it is the month of the removal. A policy that does not reach the breaking point within the horizon counts as later than one that does. Samples in which neither policy reaches it are left out.

| Definition | Interest counted |
|---|---|
| (i) | extra effort of enhancive and corrective maintenance |
| (ii) | (i) plus the extra effort of repayment |
| (iii) | (i) plus the full effort of repayment |

## Base case

| Policy | Functionality, months 120 / 240 (FP) | Principal, months 120 / 240 (person-months) | Breaking point under (i) / (ii) / (iii) (month) |
|---|---|---|---|
| Scenario #1 | 1,469 / 1,715 | 83.2 / 119.9 | 84 / 75 / 65 |
| Balanced policy | 1,472 / 1,833 | 53.3 / 87.0 | 101 / 63 / 33 |
| Scenario #2 | 1,458 / 1,931 | 12.5 / 22.7 | 78 / 29 / 13 |

The balanced policy uses weights of 0.45, 0.10, and 0.45. At month 120, its principal is 36% lower than in Scenario #1. In the 1,000 samples, it delivers more functionality with less principal than Scenario #1 in 452 (45%) at month 120 and in 864 (86%) at month 240.

## Single removal of violations

The removal takes the same share of groomative violations from the undiscovered, released, and discovered stocks. Its effort is calculated at the productivity just before the removal. It introduces no new violations. Breaking points in Scenario #1 (month):

| Removal, by additional staff | Effort (person-months) | Definition (i) | Definition (ii) |
|---|---|---|---|
| None | 0 | 84 | 75 |
| 20% of the violations at month 24 | 11 | 88 | 72 |
| 20% of the violations at month 48 | 20 | 81 | 48 |
| Fixed effort at month 24 | 10 | 87 | 72 |
| Fixed effort at month 48 | 10 | 83 | 64 |

## Sensitivity analysis, 80 runs (Fig. 9)

Latin Hypercube with SciPy (`scipy.stats.qmc`), seed 42, Scenario #1. Seven parameters are uniform within ±20% of the base value: average annual growth rate, nominal enhancive maintenance productivity, enhancive maintenance monthly productivity, average productive working monthly time, work batch size, resource allocation adjustment time, and time to discover operational violations. The productive time and the work batch size have no effect in this configuration.

The samples and their results at month 120 are in `fig9_samples.csv`. `run_fig9.py` runs them and checks the results. The option `--generate` draws the samples again.

## Sensitivity analysis, 1,000 samples (Sections 5.3 and 5.4)

Latin Hypercube, seed 42. Each sample is applied to both scenarios. The sampled values are in `samples_1000.csv`, and `run_samples.py` runs them.

| Parameter | Range |
|---|---|
| Nominal productivities (enhancive, corrective removal, groomative removal) | ±20% |
| Desired growth fraction | ±20% |
| Time to check, time to discover operational violations | ±20% |
| Bad fix rate | ±20% |
| Resource allocation adjustment time, perceived functional suitability adjustment time | ±20% |
| Productivity loss in development and in removal | ±30% |
| Exponent of the productivity loss in development | 0.7 to 1.4 |
| Violation potential, undetected share of violations, average delivered defects, requirement creep | ±30% |
| Team size | ±30% |
| Initial violations | ±50% |

Average delivered defects only set the initial violations, so this factor multiplies the last one in the table. The initial violations therefore range from 0.36 to 1.92 times their base value.

Process efficiency and the size effect are 1 in all runs. The initial library, the initial backlog, and the enhancive maintenance monthly productivity are fixed in the 1,000 samples.

## Decision test (Section 5.4)

The test asks what happens to a manager who chooses the policy with the later breaking point. A choice counts as worse when the chosen policy has both less delivered functionality and more debt at the end of the horizon. The rule uses the breaking points of the complete simulations, as if the manager knew them in advance. The table uses only the samples in which the order can be determined under all three definitions.

| | Month 120 | Month 240 |
|---|---|---|
| Samples compared | 754 | 990 |
| Definitions (i) and (ii) give opposite orders | 273 (36%) | 492 (50%) |
| Definitions (ii) and (iii) give opposite orders | 2 (less than 1%) | 8 (1%) |
| Worse choice under definition (i) | 263 (35%) | 472 (48%) |
| Worse choice under definition (ii) | 352 (47%) | 897 (91%) |
| Worse choice under definition (iii) | 352 (47%) | 905 (91%) |
| Worse choice if the policy is chosen at random (expected) | 176 (23%) | 452.5 (46%) |

The counts are the same whether debt is the principal or the total debt under any of the three definitions, because Scenario #2 has less debt in all 1,000 samples on both dates. For the same reason, always choosing Scenario #2 is never counted as worse. When the choice is worse under definition (ii), the median loss at month 240 is 195 FP of functionality and 341 person-months of total debt.

### Principal at current productivity

The option `--current-principal` values the principal at the current productivity of violation removal. Each definition is evaluated in the samples it can order, at month 240. Scenario #2 has the lower principal in all 1,000 samples.

| Definition | Samples compared | Worse choice |
|---|---|---|
| (i) | 639 | 585 (92%) |
| (ii) | 990 | 902 (91%) |
| (iii) | 1,000 | 905 (90.5%) |

This table uses the samples that each definition can order. In the 639 samples that all three definitions can order, the choice is worse in 585 (92%) under definition (i) and in 623 (97%) under definitions (ii) and (iii), and a random choice would be worse in 311.5 (49%). Definitions (i) and (ii) give opposite orders in 38 of the 639 (6%). The script prints both sets of counts in every run.

### Growth rate and monthly productivity

The annual growth rate (7.79%) is the average enhancement rate of applications with 1,000 FP in Jones (2008, Table 3-39, p. 311). In the same table, the rate goes from 6.50% for MIS, U.S. outsourced, and systems software to 11.00% for web software. The enhancive maintenance monthly productivity (4.2 FP per person-month) is an assumption. The options `--growth` and `--planning` repeat the test with other values. The table shows month 240, in the samples that all three definitions can order.

| | 7.79% and 4.2 (paper) | Growth 6.50% | Growth 11.00% | Monthly productivity 5.68 |
|---|---|---|---|---|
| Samples compared | 990 | 990 | 992 | 990 |
| Worse choice under (i) / (ii) / (iii) | 48% / 91% / 91% | 57% / 91% / 91% | 34% / 90% / 92% | 53% / 90% / 91% |
| Random choice (expected) | 46% | 45% | 46% | 45% |
| Definitions (i) and (ii) give opposite orders | 50% | 41% | 63% | 44% |
| Breaking points in the base case under (i), #1 / #2 (month) | 84 / 78 | 84 / 67 | 83 / 101 | 85 / 70 |

### Web software profile (Table 3)

The option `--web` replaces the values below with those for web software in the same tables of Jones (2008). The points below 100 FP do not change, except for requirement creep, which is also 0.03 below 100 FP. The simulations start at 1,000 FP, so this has no effect on the results. With 0.60 delivered defects per FP, the software starts with 600 released violations of each type, instead of 550. The other parameters do not change. The sampled variation around each base value is kept.

| Parameter | Base profile | Web profile |
|---|---|---|
| Annual growth rate | 7.79% | 11% |
| Nominal enhancive maintenance productivity (FP per person-month) | 5.68 | 12 |
| Requirement creep at 100 / 1,000 / 10,000 FP | 0.063 / 0.168 / 0.336 | 0.03 / 0.12 / 0.22 |
| Violation potential at 100 / 1,000 / 10,000 FP | 4 / 5 / 6 | 4 / 4.6 / 5.6 |
| Detection efficiency at 100 / 1,000 / 10,000 FP | 0.92 / 0.85 / 0.81 | 0.87 / 0.87 / 0.82 |
| Average delivered defects at 100 / 1,000 / 10,000 FP | 0.39 / 0.55 / 0.83 | 0.52 / 0.60 / 1.01 |

Jones (2008) gives no web values for 100,000 FP, so the value at 10,000 FP is kept from there on. No base case reaches 2,500 FP. The table shows month 240, in the samples that all three definitions can order.

| | Base profile | Web profile | Web, planning productivity 8.87 | Base, nominal productivity 12 |
|---|---|---|---|---|
| Options | none | `--web` | `--web --planning 8.87` | `--productivity 12` |
| Samples compared | 990 | 896 | 885 | 910 |
| Worse choice under (i) / (ii) / (iii) | 48% / 91% / 91% | 11% / 75% / 79% | 24% / 77% / 78% | 19% / 78% / 80% |
| Random choice (expected) | 46% | 39% | 39% | 40% |
| Definitions (i) and (ii) give opposite orders | 50% | 84% | 70% | 77% |
| Breaking points in the base case under (i), #1 / #2 (month) | 84 / 78 | 105 / not reached | 111 / not reached | 104 / not reached |
| Breaking points in the base case under (ii), #1 / #2 (month) | 75 / 29 | 90 / 40 | 86 / 27 | 84 / 38 |

The result under definition (i) also depends on which policies reach the breaking point within 240 months. When only Scenario #1 reaches it, the rule chooses Scenario #2, which always has the lower principal, so the choice is never counted as worse. The script prints these counts in every run.

| Definition (i), month 240 | Base profile | Web profile | Web, planning productivity 8.87 |
|---|---|---|---|
| Only Scenario #1 reaches it: samples | 237 | 546 | 486 |
| Only Scenario #1 reaches it: worse choice | 0 | 0 | 0 |
| Both reach it: samples | 753 | 350 | 399 |
| Both reach it: worse choice | 472 (63%) | 98 (28%) | 216 (54%) |
| Both reach it: random choice (expected) | 48% | 47% | 44% |

To run this profile in Vensim, change the same values in `techdebt_td_interest.mdl`.

## Decision test under different productivity losses (Fig. 25)

The productivity losses in development and in violation removal follow two curves. They are equal up to 2 groomative violations per FP. Above that density, the multiplier of removal stays at 0.33, and the multiplier of development keeps falling, to 0.1 at 3 violations per FP and to 0 at 4. This test scales the two losses separately, in the same 1,000 samples, over 240 months. The loss in development goes from 20% to 120% of the original, and the loss in corrective and groomative removal from 0% to 120%, in steps of 10%. The scale is applied to the loss of each sample, after its sampled multiplier and exponent: each productivity multiplier f becomes 1 - k(1 - f), where k is the share of the loss kept. No loss exceeds 98%, so productivity stays positive. In the base profile, no sample reaches this limit with the original losses. In the web profile, 36 samples reach it in enhancive maintenance, all in Scenario #1.

`productivity_losses.csv` has one row for each of the 143 combinations, with counts of samples. The samples left out of a combination are 1,000 minus `samples_compared`. There are no ties between the two scenarios.

| Column | Meaning |
|---|---|
| `development_loss_pct`, `removal_loss_pct` | loss kept, in percent of the original |
| `samples_compared` | samples in which the order can be determined under all three definitions |
| `reversed_i_ii`, `reversed_i_iii` | of these, samples in which two definitions give opposite orders |
| `worse_i`, `worse_ii`, `worse_iii` | of these, worse choices under each definition |
| `better_on_both_compared` | of these, samples in which one policy has more functionality and less principal |
| `s2_better_on_both`, `s2_more_functionality`, `s2_lower_principal` | the same comparison for Scenario #2, in all 1,000 samples |
| `worse_iii_all_samples` | worse choices under definition (iii), in all 1,000 samples |

Fig. 25 shows `better_on_both_compared` / `samples_compared` in the left map and `worse_ii` / `better_on_both_compared` in the right map. A policy chosen at random would be the worse one in half of the samples in which one policy is better on both measures.

| Loss in development / removal | Samples compared | Worse choice under (i) / (ii) / (iii) | Scenario #2 better on both, of 1,000 |
|---|---|---|---|
| 100% / 100% (paper) | 990 | 48% / 91% / 91% | 905 |
| 100% / 40% | 987 | 37% / 66% / 90% | 884 |
| 70% / 100% | 790 | 29% / 45% / 46% | 360 |
| 60% / 100% | 594 | 11% / 13% / 13% | 79 |

In the base profile, the 98% limit is reached only when at least one loss is scaled above 100%, and only in Scenario #1. In the 49 combinations of Fig. 25, these are the samples that reach it at some point in the 240 months:

| Loss in development / removal | At the limit in development | At the limit in violation removal |
|---|---|---|
| 60%, 70%, 80%, or 90% / 120% | 0 | 135 |
| 100% / 120% | 1 | 135 |
| 110% / 80%, 100% | 1, 2 | 0 |
| 110% / 120% | 8 | 128 |
| 120% / 60%, 80%, 100% | 1, 3, 15 | 0 |
| 120% / 120% | 49 | 111 |

Scenario #2 has the lower principal in every sample of the 143 combinations. Whenever it also delivers more functionality, definition (iii) chooses Scenario #1. When the loss in development is small, few samples reach the breaking point under definition (i), and Scenario #1 usually delivers more functionality with more debt.

## Economic measures not shown in the paper

The Vensim file also calculates these measures. Both assets include the software that existed at the start.

- Perceived tangible asset: total effort in enhancive maintenance, plus the initial library divided by the nominal enhancive maintenance productivity.
- Opportunity costs: total effort in corrective and groomative maintenance.

| Month 120 | Scenario #1 | Scenario #2 |
|---|---|---|
| Current tangible asset / perceived tangible asset | 0.68 | 0.90 |
| Opportunity costs (person-months) | 34 | 130 |
