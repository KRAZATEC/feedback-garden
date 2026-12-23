# Feedback Garden • Exploratory results

The held-out [test sweep](test.json) used seeds 101–105, with 40 synthetic consumers, eight creators, four topics, three positions and 30 ticks. Each seed ran 36 arms. No parameters were fit on test data. Each outcome is a mean over ticks within an arm and then over five independent populations. Differences pair arms within seed. Intervals use the two-sided 95% Student t formula with four degrees of freedom. These exploratory intervals are sensitive to the small sample and have no multiple-comparison correction.

## Reinforcing consumers and adaptive creators

| Policy | Utility per offered session | Creator HHI | Effective served topics | Paired utility difference vs popularity [95% interval] |
|---|---:|---:|---:|---:|
| Popularity | .3433 | .3741 | 2.778 | reference |
| Exploration | .4523 | .1530 | 3.856 | +.1091 [.0889, .1292] |
| Diversity | .5065 | .2201 | 3.891 | +.1632 [.1198, .2066] |
| Random | .2761 | .1345 | 3.872 | −.0672 [−.1064, −.0280] |
| Affinity | .5265 | .2298 | 2.646 | +.1832 [.1568, .2097] |
| Privileged oracle | .8172 | .1847 | 3.967 | +.4739 [.4381, .5097] |

Random ranking produced the lowest exposure concentration and lower utility than popularity here. Affinity had higher utility than diversity reranking while serving fewer effective topics. With satiation, diversity's paired utility advantage over popularity shrank to .1193 [.0919, .1466]. With fixed preferences it was .1650 [.1349, .1951]. Creator retention differences are exactly zero by design. The JSON includes every arm, raw per-seed means, additional outcomes, runtime and empirical Pareto indices. Higher utility, effective topics and retention and lower creator HHI define the sampled frontier. The oracle uses privileged inputs. These comparisons cannot establish a global optimum.

## Timing an intervention

[Branch results](branches.json) use one seed (42), 200 ticks and a popularity control. Branches inherit the same starting state and warm observation history at each fork. The last 50 ticks gave the following mean differences against aligned control ticks.

| Change | Utility | Creator HHI |
|---|---:|---:|
| Exploration from start | +.3662 | −.2271 |
| Diversity from start | +.4343 | −.1975 |
| Diversity after tick 100 | +.2785 | −.1136 |
| Diversity and frozen creator strategy after tick 100 | +.2811 | −.1039 |
| One-tick topic shock at tick 101 | −.0008 | .0000 |

The late switch yielded a smaller utility increase in this trajectory. The shock had no measured final-window effect on creator HHI. This is one modeled population, with no estimate of generalization. The protocol does not identify causal effects on real users. Persistent cold-start tie ordering, fixed creator populations, homogeneous choice sensitivity, synthetic quality and a short horizon limit interpretation. The blueprint's reading list is background for future review. No literature novelty or external validation is claimed.

## Reproduction

Use `uv run garden benchmark --split test --output replication.json` and `uv run python research/protocol.py`. Compare scientific fields separately from timestamps, hardware, IDs and duration. Windows 11, Python 3.12.12, Intel family 6 model 154, 8.26 GB installed RAM. The 180-arm test sweep took 7.27 seconds. In the protocol process the headless 30-tick fixture took 0.057 seconds and the 300-user, 30-creator, 300-tick fixture took 2.965 seconds. Windows reported a process peak working set of 53,301,248 bytes through the larger fixture. These measurements exclude persistence, API and browser workloads. Timing varies across runs.

