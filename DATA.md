# Data guide

Frozen Singularity Index export dated 2026-12-18. Join on model ID, never on display name.
Blank cells and ? mean unavailable. A missing measurement is different from zero.
Files below are under data/. URLs record provenance and must stay offline.

## Start here

- targets.csv lists the required IDs. The packaged Assisted track omits the supplied examples.
- references.csv has 206 non-leak reference sizes in billions. The 182 official rows use
  the index's provider or published specification classification. The 24 family rows
  borrow a sibling size or infer it from a name or specification. These are weaker evidence.
  active_b is the active subset when available. Model branding can differ from total_b.
- architecture.csv gives organizer annotations. Y means looped, N means conventional,
  ? means unknown. Coverage is sparse. Gemini 4, marked GPT variants, Nanbeige 4.3-3B
  and 4.3-33B, Qwen 4 35B-A3B, Inkling 2 Mini and GLM 5.4 have Y labels.
  These annotations are assumptions for this task and do not establish vendor confirmation.
- signals.csv has 38 convenience fields beside id. coverage.csv counts nonmissing entries
  in the catalog and original 40-model pool. These fields are correlated and have unequal coverage.
- anchors.csv appears only in Assisted packets. Each total_b is a private reference estimate
  released for calibration. It can be wrong.

## Signal definitions

lab, date, open and looped describe the publisher, release and architecture.
si is the index score, si_lo and si_hi its reported bounds, n its reported coverage,
and aeci the aggregate in efforts.json. profile_count counts available profiles.
best_effort_usd uses the highest-SI priced nonpersistent profile. adjusted_usd divides
that price by the index's subsidy factor, defaulting to one. Both may be estimated.
effort_gain divides the SI change between extreme qualifying effort profiles by the
number of effort steps. Profiles require at least three observed scores. Steps run
none, minimal, low, medium, high, xhigh, max. relative_tokens is the median across
benchmarks of log10 answer plus reasoning token count relative to its benchmark's
median log10 count. Use the largest count per model on benchmarks with 20 or more models
and at least three eligible readings per model across benchmarks.

The 14 columns from aa-output-speed through epoch-eci are medians of finite observation
values by model and benchmark ID in source units. Look up units and definitions in
sources.csv. They cover throughput, latency, API and task prices, reliability, providers,
usage, tokens and external capability. The ten median_ columns summarize normalized
included scores by primary category without weighting. Different models took different
tests. Category medians are descriptive and can reflect test selection.

## Full tables

- models.csv and index.json contain model attributes, rankings, eligibility and score data.
  The models.csv anchor column concerns SI calibration only. It is not a size.
- benchmarks.csv and sources.csv describe tests, units, provenance, inclusion and weights.
- scores.csv contains normalized results including archived and excluded rows.
- observations.csv contains 49,921 original observation rows. Use modelId and benchmarkId.
  raw/ contains the individual source CSVs with additional fields. These overlap heavily.
  PretrainBench finalModelParamsBillions describes a model produced during that task.
- efforts.json contains effort profiles, observed and estimated results and subsidy factors.
  api/ contains the site's public JSON API snapshots, including duplicate views and news.

The original observations, metrics and annotations remain attributable to their listed
sources. Source terms still apply. The site size predictions, intervals, fitted sensitivity
tables, model coefficients, answer-derived validation data and executable client bundles
are intentionally excluded. Disclosed size references are provided separately.
