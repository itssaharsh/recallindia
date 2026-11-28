# Spot-check — run 20261128T090755Z-q7m2
Fixed sample (S=13 shards): the first BP of S01, S03, S04, S06, S07, S08, S10, S11, S12 and S13; no web_fetch rows and no page_unreadable rows exist. Pages re-read with aws___read_documentation in two calls of five URLs. Checked by the reviewing agent, not machine-verified.

| BP ID | shard | outcome quote found | tail quote found | total_length row / now | pass |
| --- | --- | --- | --- | --- | --- |
| SEC11-BP01 | S01 | yes | yes | 7217 / 7217 | pass |
| SEC03-BP01 | S03 | yes | yes | 10168 / 10168 | pass |
| SEC05-BP01 | S04 | yes | yes | 6716 / 6716 | pass |
| SEC08-BP01 | S06 | yes | yes | 6610 / 6610 | pass |
| SEC09-BP01 | S07 | yes | yes | 7871 / 7871 | pass |
| SEC04-BP01 | S08 | yes | yes | 8573 / 8573 | pass |
| SEC07-BP01 | S10 | yes | yes | 5454 / 5454 | pass |
| SEC01-BP01 | S11 | yes | yes | 6678 / 6678 | pass |
| SEC01-BP05 | S12 | yes | yes | 7072 / 7072 | pass |
| SEC10-BP01 | S13 | yes | yes | 7524 / 7524 | pass |

Totals: 10 sampled, 10 passed, 0 shards redone, 0 unreadable lines. Anti-pattern quotes checked where not none: SEC08-BP01, SEC01-BP01, SEC01-BP05, SEC10-BP01 found.
