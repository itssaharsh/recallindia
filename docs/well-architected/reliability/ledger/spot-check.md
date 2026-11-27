# Spot-check — run 20261127T200500Z-q7m2
Fixed sample: the first BP of S01 and of the shards at positions ceil(i x 16 / 10), i = 2..10 (S04, S05, S07, S08, S10, S12, S13, S15, S16). No web_fetch rows and no page_unreadable rows. Pages re-read with aws___read_documentation (mcp_read), agent-checked, not machine-verified.

| BP ID | shard | outcome quote found | tail quote found | total_length row / now | pass |
| --- | --- | --- | --- | --- | --- |
| REL06-BP01 | S01 | yes | yes | 6580 / 6580 | pass |
| REL11-BP05 | S04 | yes | yes | 6228 / 6228 | pass |
| REL05-BP01 | S05 | yes | yes | 6816 / 6816 | pass |
| REL04-BP01 | S07 | yes | yes | 7483 / 7483 | pass |
| REL09-BP01 | S08 | yes | yes | 6305 / 6305 | pass |
| REL10-BP01 | S10 | yes | yes | 9912 / 9912 | pass |
| REL12-BP01 | S12 | yes | yes | 6446 / 6446 | pass |
| REL07-BP01 | S13 | yes | yes | 7301 / 7301 | pass |
| REL01-BP04 | S15 | yes | yes | 6277 / 6277 | pass |
| REL02-BP01 | S16 | yes | yes | 8547 / 8547 | pass |

Totals: 10 sampled, 10 passed, 0 shards redone, 0 unreadable lines. Anti-pattern quotes recorded on the sampled rows were also found on their pages.
