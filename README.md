# Route Comparison Receipt

Independent, offline portfolio prototype inspired by [Conifer's model routing product](https://www.ycombinator.com/companies/conifer). It does not connect to Conifer, route model calls, collect telemetry or improve model capability. It checks a synthetic, already-recorded evaluation of fixed versus routed model arms on book-title formatting examples. The fixture's validity labels and costs are invented; this does not perform actual grading.

## Run

Python 3.10+, standard library only.

```bash
python main.py demo.json
python -m unittest discover -v
```

The demo intentionally exits 1 (HOLD). Both arms match only three of five observed request IDs. One routed record is missing and another has a different revision. On the three matched requests:

| Metric | Fixed | Routed |
| --- | ---: | ---: |
| Mean cost per request | 10 | 6 |
| Valid outputs | 3 | 1 |
| Cost per valid output | 10 | 18 |

All costs are fictional integer microcents. A cheaper run per request can still cost more per valid answer. This is evidence about the matched subset only, not a winner recommendation or a claim about actual providers.

## Contract

Input: JSON object with arrays `fixed` and `routed`. Each row has a nonblank string `request_id`, a nonblank string `revision` (representing the exact immutable fixture and evaluation revision), a nonnegative integer `cost_microcents`, and a boolean `valid`. The caller should include every expected case in at least one arm; an ID missing from both arms is not detectable from this input. Duplicate IDs even with identical records are excluded; no arbitrary first-wins or deduplication. Missing and mismatched records are excluded, not imputed. A human should separately verify that trials sharing a revision actually used identical inputs, rubric, and other comparison conditions.

The two matched arms contain identical IDs and revisions, making the matched-only denominator explicit. Sum every matched request's cost, even failures. Compute average cost per request and total cost divided by valid outputs separately. Fractions are exact `{"numerator": n, "denominator": d}`, and undefined ratios are null. Sorting by ID yields deterministic receipts. No confidence intervals or significance claims.

- Exit 0: COMPARABLE (full observed coverage, both arms have at least one valid output; **not** a winner, deployment gate or statistical conclusion).
- Exit 1: HOLD (missing, duplicated, mismatched, empty, or zero-valid evidence; metrics are diagnostic only).
- Exit 2: MALFORMED (input schema violation, invalid JSON, or unreadable file).
