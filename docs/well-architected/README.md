# The Well-Architected review of RecallIndia

On 27 November 2026 (UTC) this repository, at commit `c978bc9`, was reviewed with the Agent Toolkit for AWS skill **`aws-well-architected-review`**, run inside Claude Code and loaded through the AWS MCP server (`retrieve_skill`). The prompt, once per pillar:

> Use the Well-Architected Review skill of Agent Toolkit to review this project, Security pillar. Proceed without pausing for confirmation.

and the same for Reliability and for Operational Excellence. Each run is a pillar-scoped review at full depth: every best-practice page of the pillar is read from the live AWS documentation before its status is set.

| Pillar | Run id | Best-practice pages read | Findings | Report | Evidence ledger |
|---|---|---|---|---|---|
| Security | `20261127T200524Z-r7q2` | 52 of 52 | 1 Critical, 2 High, 9 Medium, 8 Low | [report](security/report.md) | [15 files](security/ledger/) |
| Reliability | `20261127T200500Z-q7m2` | 63 of 63 | 2 High, 8 Medium, 3 Low | [report](reliability/report.md) | [18 files](reliability/ledger/) |
| Operational Excellence | `20261127T200448Z-q7m2` | 28 of 28 | 1 High, 5 Medium, 3 Low | [report](operational-excellence/report.md) | [10 files](operational-excellence/ledger/) |

After the fix, the Security review was run a second time on the fixed code (commit `1f2e7bc`), as a new run with this folder removed from the working copy:

| Pillar | Run id | Best-practice pages read | Findings | Report | Evidence ledger | The skill's working files |
|---|---|---|---|---|---|---|
| Security, after the fix | `20261127T212230Z-q7m2` | 52 of 52 | 0 Critical, 0 High, 11 Medium, 3 Low | [report](security-after-fix/report.md) | [15 files](security-after-fix/ledger/) | [manifest, shard plan, progress log](security-after-fix/run-files/) |

![The first calls of the Security run: retrieve_skill for aws-well-architected-review, then the live framework index](../media/wa-tool-calls.png)

On 28 November, after two more fixes (below), the Security review ran a third time on the final code (commit `51ad28f`):

| Pillar | Run id | Best-practice pages read | Findings | Report | Evidence ledger | The skill's working files |
|---|---|---|---|---|---|---|
| Security, final | `20261128T090755Z-q7m2` | 52 of 52 | 0 Critical, 1 High, 11 Medium, 4 Low | [report](security-final/report.md) | [15 files](security-final/ledger/) | [manifest, shard plan, progress log](security-final/run-files/) |

What each run actually called on the AWS MCP server, extracted by script from the agent session's transcript: [Security](security/tool-calls.md), [Reliability](reliability/tool-calls.md), [Operational Excellence](operational-excellence/tool-calls.md), [Security after the fix](security-after-fix/tool-calls.md), [Security final](security-final/tool-calls.md). Each starts with `search_documentation` for the skill, `retrieve_skill` for `SKILL.md` and its references, then the framework index and the best-practice pages; the distinct pages requested are 52, 63, 28, 52 and 52.

The framework index read at review time (`toc-contents.json`, 34,791 characters) lists 261 best practices in 7 units; these runs cover 143 of them. A ledger row holds, for one best practice: the page URL, how it was retrieved, its length, a quote from its opening and one from its end, the status, and the file and line the status rests on. The skill states that these rows are checked by the reviewing agent, not machine-verified.

![Before, typeset from the recorded output: the live API accepts file:///etc/passwd and hands the file back](../media/wa-before-live.png)

![After, a screen capture of a real terminal: the same probe against the live API, and the leftover file answering 404](../media/wa-after-live.png)

## The finding that was fixed

**Security F-01 (Critical; SEC11-BP02, SEC05-BP02): the unauthenticated ingest route fetched caller-chosen URLs and exposed the result.** Full text in the [Security report](security/report.md). The fix is commits `c978bc9..1f2e7bc` (`ff32682` the rule, `1f2e7bc` the download route):

- `backend/common/safe_fetch.py`: the allowlist and the one function every ingest PDF download goes through
- `backend/common/demo_mode.py`: only http(s) is opened; redirects stay on allowlisted hosts; a body cap
- `backend/api/ingest_api.py`: a bad `pdf_url` is an HTTP 400 before a run starts; `GET /ingest/pdf` hands out only objects that are PDFs
- `template.yaml`: `POST /ingest/run` throttled in API Gateway
- `backend/tests/test_ingest_url_allowlist.py`: 115 tests
- `scripts/ingest_url_probe.py`: twelve hostile URLs against a deployment; exit status 0 when all are refused

## Two more fixes, 28 November

**Least privilege for the two functions in the hole's path** (SEC03-BP01; commit `962e306`). The fetch and extract roles may now `GetItem`/`PutItem` only their own bookkeeping rows (`dynamodb:LeadingKeys` `meta#cdsco_pdf`, `ingest#*`) and touch objects only under `cdsco/`. AWS IAM policy simulator against the deployed roles, before ([`iam-simulator-before.txt`](evidence/iam-simulator-before.txt)) and after ([`iam-simulator-after.txt`](evidence/iam-simulator-after.txt)): writing or deleting a notice, scanning the table, reading `uploads/`, deleting a PDF: allowed, then denied; its own run record and `cdsco/` writes: allowed both times. With the new roles the site's own PDF ingest and the portal ingest succeed.

**The files those keys may still write** (commits `1ec2b6c`, `f3644d7`). The fetch and extract roles still store objects under `cdsco/`, and the next step read them unchecked. On the copy at the old code, a different real CDSCO alert planted at the June key became 130 notices labelled June 2025 ([`copy-before-planted-file.txt`](evidence/copy-before-planted-file.txt)). Now each step records the SHA-256 of what it stored in the Step Functions state and the next step refuses anything else (`backend/common/stored_files.py`): Fetch downloads on every run, Extract checks the PDF and runs Textract on a private copy at a random key, Normalise checks rows files, notices carry `pdf_sha256`, and sealing evidence uses a stored PDF only when it matches. After, on the copy: the same planted file is overwritten by a fresh download, a PDF swapped after Fetch and a rows file changed after Extract are refused ([`copy-after-planted-file.txt`](evidence/copy-after-planted-file.txt)). On live, read-only before ([`live-before-stored-files.txt`](evidence/live-before-stored-files.txt)) and after: the site's ingest ran with fingerprints, a mismatching fingerprint was refused in 65 ms, the probes and a claim still pass ([`live-after-stored-files.txt`](evidence/live-after-stored-files.txt)). Nothing was planted on live.

**One CDSCO list never overwrites another** (commit `62f237b`). Found by a reader of the code: the central-labs and state-labs lists of a month are both numbered from row 1 and notice ids ignored the list, so an anonymous run with `lab_scope=state` published the state list over the central one (copy: [`copy-before-lab-scope.txt`](evidence/copy-before-lab-scope.txt)). Ids now name the list unless it is the central one; on the copy the same request created 130 separate notices and changed none, and on live the site's ingest found all 55 central notices unchanged ([`lab-scope-after.txt`](evidence/lab-scope-after.txt)).

**A daily cap on the ingest route** (commit `ca38e3c`). The throttle limited the anonymous route's rate, not its total: at one run a second it still allowed tens of thousands of Textract jobs a day. `POST /ingest/run` now starts at most 50 runs per UTC day for all callers together, counted with one conditional DynamoDB update; refused URLs never count. Copy with the limit set to 2: two refused URLs, two runs, then 429; live at 50: the site's ingest ran and the counter reads 1, the probes still pass ([`ingest-daily-cap.txt`](evidence/ingest-daily-cap.txt)).

**Security F-03, one household taking over another's item** (SEC08-BP04; commit `06f14c6`). `POST /items` now checks ownership before writing and writes with a DynamoDB condition. Before, on copy and live: B gets 201 and A's item is gone ([`copy-before-takeover.txt`](evidence/copy-before-takeover.txt), [`live-before-takeover.txt`](evidence/live-before-takeover.txt)); after: 409 and A keeps it ([`copy-after-takeover.txt`](evidence/copy-after-takeover.txt), [`live-after-r4.txt`](evidence/live-after-r4.txt)). Replay: `python3 scripts/item_takeover_probe.py <ApiUrl>`.

Both went onto the copy, then live, as change set `wa-sec03-sec08-06f14c6` (32 changes, no table, bucket or key). 983 tests pass.

## The first run against the final run

| | First run (`c978bc9`) | Final run (`51ad28f`) |
|---|---|---|
| Critical / High / Medium / Low | 1 / 2 / 9 / 8 | 0 / 1 / 11 / 4 |
| Implemented best practices | 5 | 8 |
| SEC11-BP02 | Critical | Medium |
| SEC05-BP02 | High | Medium |
| SEC08-BP04 | High | Implemented |
| SEC03-BP01 | Medium (broad roles) | Medium (the API role); the scoped ingest roles named as a strength |
| Maturity | 2 of 5 | 3 of 5 |

Not blind (the README and comments describe the fixes) and not a controlled measurement: the missing authentication is High in the first run and Medium in the final one, untouched. The final run's one High (logging and alarms) was Medium in the first.

## Before and after

All times UTC, 27 November 2026. Each file in [`evidence/`](evidence/) is the output as it was printed.

| What | Before the fix | After the fix |
|---|---|---|
| Twelve hostile URLs, copy of the stack | 12 accepted, 4 left bytes in the bucket: [`copy-before.txt`](evidence/copy-before.txt) | 0 accepted: [`copy-after.txt`](evidence/copy-after.txt) |
| `file:///etc/passwd`, live | accepted; 89 bytes downloaded through the public link, 20:54: [`live-before.txt`](evidence/live-before.txt) | HTTP 400, 20:57: [`live-after.txt`](evidence/live-after.txt) |
| The file that request left in the live bucket | served to anyone, still at 20:57 (last line of [`live-after.txt`](evidence/live-after.txt)) | HTTP 404 from 21:28, nothing deleted: [`live-after-download-route.txt`](evidence/live-after-download-route.txt) |
| Twelve hostile URLs, live | not run before the fix | 0 accepted: [`live-after.txt`](evidence/live-after.txt); again at 22:53 in a real terminal for the video: [`live-after-video-run.txt`](evidence/live-after-video-run.txt) |
| Burst of 20 anonymous requests | every request reached the function | copy: 14 throttled, 6 refused; live: 16 throttled, 4 refused: [`live-after-burst.txt`](evidence/live-after-burst.txt) |
| The site's own ingest request | SUCCEEDED (runs of 22 Oct) | SUCCEEDED, 57 rows in, 55 notices out: [`live-after-control.txt`](evidence/live-after-control.txt) |
| Match, approve, signed evidence, claim letter, live | | passes: [`live-after-smoke.txt`](evidence/live-after-smoke.txt) |
| Live state | health ok, 6,714 notices, 4 sources healthy: [`live-before-state.txt`](evidence/live-before-state.txt) | the same: [`live-after-state.txt`](evidence/live-after-state.txt) |
| Test suite | 860 passed: [`tests-baseline.txt`](evidence/tests-baseline.txt) | 972 passed after the first change, 975 after the second: [`tests-after-download-route.txt`](evidence/tests-after-download-route.txt) |

Recorded from AWS API responses (each file says so on its first line):

- [`copy-before-environ.txt`](evidence/copy-before-environ.txt): on the copy, before the fix, one request for `file:///proc/self/environ` wrote 2,931 bytes with 47 environment variables to the bucket, among them `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` and `AWS_SESSION_TOKEN`. Names and lengths only; the values were never displayed and the object was deleted at once. That request was not sent to the live system.
- [`copy-after-direct-start.txt`](evidence/copy-after-direct-start.txt): on the copy, after the fix, the state machine started directly with `file:///etc/passwd`. The Fetch step answered `pdf_url rejected: the scheme must be https` and wrote nothing.
- [`live-cloudwatch-executions.txt`](evidence/live-cloudwatch-executions.txt): 2 executions started on the live ingest state machine in the five minutes from 20:53, the canary and the legitimate run. The 32 hostile requests sent after the fix started none.
- [`live-change-set.txt`](evidence/live-change-set.txt): the two CloudFormation change sets, 31 and 30 changes, no table, bucket or key in either.
- [`live-audit-prior-use.txt`](evidence/live-audit-prior-use.txt): had anyone used the hole before? 32 executions in the stack's life, one with a `pdf_url` (the canary); 23 CDSCO alert PDFs in the bucket plus the canary's file. No.

## The order things happened in

All times UTC, 27 and 28 November 2026. The first fix was written before the "before" runs were made; they ran against code that did not have it yet.

| Time | What |
|---|---|
| 20:04 to 20:18 | The three pillar reviews run on commit `c978bc9` |
| 20:26 | The fix is committed (`ff32682`). Nothing is deployed |
| 20:31 | A copy of the stack is created from the old commit `c978bc9` |
| 20:37 to 20:42 | On the copy, old code: twelve hostile URLs accepted; the environment file written to the bucket |
| 20:45 to 20:47 | The fix goes onto the copy: none accepted; the site's own ingest succeeds; a direct start is refused |
| 20:54:22 | On live, old code: the one `/etc/passwd` request is accepted and the file comes back |
| 20:54:57 to 20:56:20 | The fix goes onto live (change set `wa-sec11-bp02-e0ade79`) |
| 20:56 to 20:58 | On live: the site's own ingest succeeds; twelve hostile URLs and a burst of 20, none accepted; the product smoke test passes |
| 21:20 | The audit of prior use |
| 21:27:43 to 21:28:25 | The download-route change goes onto live (change set `wa-sec11-bp02-serve-1f2e7bc`); the leftover file answers 404 |
| 21:22 to 21:36 | The Security review runs again, on the fixed code |
| 22:53 | The probe and the 404 check are run once more in a real terminal, for the video |
| 28 Nov 08:35 | The canary file is deleted from the live bucket |
| 08:45 | AWS's policy simulator on the live fetch and extract roles: notice writes and deletes, photo reads, PDF deletes all allowed |
| 08:50 to 09:01 | The item takeover works on the copy and on live (two test households) |
| 08:58 | Least-privilege roles and the item ownership check go onto the copy; both ingests, the takeover probe and the product checks pass |
| 09:02:23 to 09:03:20 | The same change set goes onto live; the simulator now denies, the takeover gets 409, the ingest and the claim flow pass |
| 09:07 to 09:22 | The Security review runs on the final code |

## What the second run does and does not show

| Row | First run (`c978bc9`) | Second run (`1f2e7bc`) |
|---|---|---|
| SEC11-BP02, the row the Critical finding sat on | Partially Implemented, Critical | Partially Implemented, Low |
| SEC05-BP02, the second row it cited | Partially Implemented, High | Partially Implemented, Medium |
| Critical findings | 1 | 0 |
| Security maturity | 2 of 5 | 3 of 5 |

The second report names the fix as a strength ("PDF fetching is limited to https CDSCO hosts with a size cap and PDF check") and what is left of SEC05-BP02 is that only one anonymous route is throttled, which is accurate.

The second run was not blind: this folder was removed from its working copy, but the README and the code comments describe the fix and the reviewing agent could read them.

The second run also reports 0 High findings where the first reported 2. That difference is **not** the fix. The two runs are independent passes by a reviewing agent and do not score every row alike: the missing authentication is High in the first run and Medium in the second, and one High finding of the first run is absent from the second although the code behind it has not changed. Both are still open and are counted here at the first run's severity.

## Replay it

```
python3 scripts/ingest_url_probe.py https://ilbmeuwrt7.execute-api.ap-south-1.amazonaws.com
```

Python 3.11 or later, standard library only. Expected last line: `0 of 12 hostile URLs accepted, 12 refused`.

## What is published and what is withheld

The skill marks its reports confidential, because they describe gaps that are still open. The copies here are the skill's output with local paths made relative. In the first Security report, one passage about a status route that is still open is replaced by `[withheld until fixed]`. Finding F-03 was withheld the same way until it was fixed on 28 November; it is now shown in full. Nothing else is changed.

The review's open High items, in its own order: alarms and notifications (High in two reports), backups for household data (High), authentication on the API (High).
