# Feedback Garden 0.2 • Controlled experiments

## Protocol

The release split uses populations 201–210, distinct from train, validation and the earlier test split. No policy was tuned against these results. Each of the ten seeds ran six policies, three preference models and both frozen and adapting creator strategies for 30 ticks with 40 consumers, eight original creators, four topics and three slots. This design was repeated with creator credits off and on. All 720 results are in [fixed population](release-fixed.json) and [credit economy](release-economy.json). Rerun with `uv run garden benchmark --split release --output fixed-new.json` and add `--economy` for the second condition using another output name.

For each outcome, average defined tick values within a run, then average equally across seeds. Paired differences subtract popularity under the same behavior, adaptation and credit settings. Intervals use 95% two-sided Student t limits with nine degrees of freedom on paired seed differences. These are exploratory comparisons without adjustment for multiple testing. Only variation across simulated populations is represented. Raw rows include final retention, empty sessions, per-initial-user utility and config hashes.

## Reinforcement and adaptive publishing with credits

| Policy | Utility per offered session | Difference vs popularity [95% interval] | Creator HHI | Mean original retention |
|---|---:|---:|---:|---:|
| Popularity | .3281 | reference | .3741 | 58.33% |
| Exploration | .4465 | +.1184 [.0986, .1382] | .1553 | 99.33% |
| Diversity | .4899 | +.1617 [.1383, .1852] | .2538 | 74.67% |
| Random | .2671 | −.0611 [−.0797, −.0425] | .1335 | 100% |
| Affinity | .5096 | +.1814 [.1597, .2032] | .2410 | 82.71% |
| Privileged oracle | .7295 | +.4014 [.3861, .4166] | .1884 | 94.12% |

Retention averages the share of original creators active at each tick's close. It is not the survival rate at the last tick. Random ranking retained the entire cohort while yielding lower utility than popularity. The diversity policy raised utility relative to exploration but retained fewer creators. The privileged arm has access to utility, so it is a diagnostic reference only. Pareto indices in each JSON maximize utility, effective served topics and retention while minimizing creator HHI within the measured arms.

With credits off the corresponding diversity policy produced .5032 utility and .2249 HHI. The economic treatment changes the quality distribution as well as the exit rules. Its effect cannot be interpreted as an isolated estimate of attrition.

## Timing and sensitivity

The additional [130 trajectories](sensitivity.csv) cover thirteen cases across the same ten release seeds. [Design and intervals](sensitivity.json) include the final 20-tick mean and slope, tick 31, base utility and final retention. The reference uses popularity, credits on, adaptive creators and 60 ticks. The primary timing contrast changes ranking to diversity after tick 30 or from the start. Utility is per initial user, counting inactivity and outside choices as zero. The late switch reduced mean utility relative to the early switch by .1070 [−.1244, −.0896]. Relative to continuing popularity, the late switch increased it by .1354 [.0845, .1863].

Freezing strategy produced a difference of −.0073 [−.0349, .0203], consistent with either sign. Less concentrated Dirichlet sampling also gave an interval spanning zero. Changing the grace period or allowing periodic entry produced zero measured difference in the final-window utility for this particular comparison. Changing response sensitivity reduced that outcome by .1270 [−.1621, −.0920]. Rerun with `uv run python research/sensitivity.py`.

[Two-hundred-tick paths](branches.json) retain the longer single-seed timing comparison as a separate diagnostic. The two release sweeps took 25.22 and 25.66 seconds. Their respective process peak working sets were 106,889,216 and 107,106,304 bytes. The 300-user headless fixture took 4.27 seconds and peak working set was 54,657,024 bytes through that fixture. These are local Windows measurements, excluding the browser.

This evidence is conditional on the chosen response model, birth process, fixed effort or adjustment rule, one publication per active slot, position weights and initial credits. Replacements can restore active supply without restoring membership of the original cohort. No empirical claims about real people, financial returns, or platform outcomes are intended. See the [literature review](LITERATURE.md).

