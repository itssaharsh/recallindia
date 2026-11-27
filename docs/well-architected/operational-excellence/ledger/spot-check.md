# Spot-check — run 20261127T200448Z-q7m2
Fixed sample: the first BP of every shard (8 shards, so every shard). Pages re-read fresh with aws___read_documentation (agent-checked, not machine-verified).

| BP ID | shard | outcome quote found | tail quote found | total_length row / now | pass |
| --- | --- | --- | --- | --- | --- |
| OPS01-BP01 | S01 | yes | yes | 9944 / 9944 | pass |
| OPS06-BP01 | S02 | yes | yes | 12298 / 12298 | pass |
| OPS03-BP01 | S03 | yes | yes | 7306 / 7306 | pass |
| OPS04-BP01 | S04 | yes (antipattern_hit also found) | yes | 8808 / 8808 | pass |
| OPS02-BP01 | S05 | yes | yes | 7135 / 7135 | pass |
| OPS02-BP04 | S06 | yes (antipattern_hit also found) | yes | 10188 / 10188 | pass |
| OPS05-BP01 | S07 | yes | yes | 6914 / 6914 | pass |
| OPS07-BP01 | S08 | yes | yes | 11401 / 11401 | pass |

Totals: 8 sampled, 8 passed, 0 shards redone, 0 unreadable lines, 0 web_fetch rows.
