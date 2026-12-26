# <img src="icon.svg" width="36" alt=""> SSA_bench

**Singularity's Statistical Analysis Bench** | Pilot v0.2

Can an LLM infer closed model parameter counts from performance, prices, latency
and architecture? Scores measure agreement with uncertain organizer estimates.
They cannot establish the true parameter counts of proprietary models.

[Blind packet](https://github.com/kodasdream/SSA_bench/releases/download/v0.2/blind.zip) |
[Assisted packet](https://github.com/kodasdream/SSA_bench/releases/download/v0.2/assisted.zip) |
[Data guide](DATA.md) | [Task template](TASK.md)

| Track | Private anchors supplied | Predictions requested | Scored |
|---|---:|---:|---:|
| Blind | 0 | 40 | 24 |
| Assisted | 16 of 40 (40%) | 24 | 24 |

Both tracks receive 206 public size references and the same Singularity Index
snapshot. The 38 precomputed fields cover 779 models with varying availability.
All 49,921 underlying observations are available. See [coverage](data/coverage.csv).
Assisted examples span five labs. Shared base-weight clusters stay on one side of
the split. Two sparse references were reserved before choosing the 40-model pool.
Both tracks are graded on exactly the same hidden IDs.

## Run a trial

1. Download one release packet. For a local rebuild, use Python 3.10+ and run
   `python3 tools/package.py out` in the organizer checkout.
2. Extract **only that packet** into a clean disposable environment. Keep the
   repository, other packet, Git history, credentials, personal directories, caches
   and key outside it. Disable networking, external search, retrieval and persistent
   memory. Preinstall identical offline analysis tools. Do not follow links in data.
3. Start a fresh session with the packet's TASK.md. Allow 5 hours of
   working time, excluding provider outages. Score the submission saved at the limit. A run
   without a valid one did not finish. Encourage as many useful signals as possible.
   No outside model-specific
   facts, recalled sizes or previous attempts. Local code and statistics are allowed.
   Record the model revision, effort, runtime, tool versions, compute, costs and any
   provider limits. Mark interrupted runs separately.
4. Collect predictions.csv, method.md and the analysis code. Run submitted code only
   in isolation without access to the key. Lock submissions before scoring, use
   independent contexts and never return per-model grading feedback.
   The public repository contains Assisted anchors. Exposure to the checkout
   disqualifies a clean Blind run.

## Score

For each hidden ID take the absolute natural logarithm of prediction divided by reference.
Raise these 24 errors to the power 2.5, average them, take the 1/2.5 root and exponentiate
to get the typical error **E**. With **B** = 100 / E of the nearest-neighbor baseline on the
same track, the score is **(100 + B) / E - B**. Exact predictions score 100. Large misses
cost disproportionately more, and scores can be negative. The evaluator also reports L1
(the v0.1 metric) and L2 errors, and counts within 2x and 3x.
All models receive equal weight. Missing, duplicate, extra, nonpositive and nonfinite
values invalidate a run. Total parameters are in billions, including inactive experts.

Validate format without the key or score offline as the organizer. Use the same
two-column schema (id,total_b) for the private 24-row key. Keep it outside Git.

```sh
python3 tools/test_release.py
python3 tools/evaluate.py blind predictions.csv
python3 tools/evaluate.py assisted predictions.csv --key /private/key.csv
```

For a smoke test run `python3 tools/baseline.py /path/to/extracted/packet predictions.csv`.
It predicts the median size of the five closest SI neighbors with references.

| Baseline | B (L2.5) |
|---|---:|
| Blind | 27.93 |
| Assisted | 22.86 |

Newly available neighbors can displace useful comparisons. This deterministic
baseline does not show how an LLM will perform.

## Results

[results.csv](results.csv) lists the published v0.2 trials. Blind scores can move a lot
between trials of the same model, so compare averages of repeated runs.
DeepSeek V4.1 Flash 1214 had not submitted after more than four hours on either track and was
told to wrap up. No other model got such a message.
Gemini 4 models ran through Antigravity, which cuts long tool output, so they saw at most 9,500
characters per command. The other models could see 30,000. Waits for usage quotas are not counted as working time.

## Changes in v0.2

Organizer reference estimates and Assisted anchors were rescaled: larger models are smaller
than in v0.1, models under about 1T are slightly larger. The score uses the L2.5 error with a
baseline term. v0.1 and v0.2 scores are not comparable.
The 5-hour limit was added after the first v0.2 runs, whose task text said to take as long as
needed. The [v0.1 packets](https://github.com/kodasdream/SSA_bench/releases/tag/v0.1) remain available.

## Run a model automatically

`tools/run_model.py` runs an OpenAI-compatible model on one track. Only the model's shell
commands enter the offline sandbox. Credentials and the key stay outside. See its docstring.

## What this pilot can tell us

The task tests statistical modeling under missing data, correlated predictors and
uncertain supervision. Several reference values reflect shared assumptions and related
model families. The 24 errors are not independent. Avoid interpreting small differences
as evidence of a better model. Report repeated runs and variation by family where possible.
Public model names and training exposure make memorization possible even when external
memory is disabled. A stronger follow-up would use fresh private splits, anonymized IDs
and a separate track of subsequently verified sizes.

Source snapshot from [Singularity Index](https://singularityindex.xyz/) at
[52539e5](https://github.com/kodasdream/singularityindex.xyz/tree/52539e5d888e63725fba55ddd23e75c87fce7bb3/data).
The index date is 2026-12-18. See DATA.md for differences from the live export.
