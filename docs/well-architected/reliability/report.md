# Well-Architected Review: RecallIndia

> **Published copy.** The skill marks its reports confidential because they describe gaps that are still open. This copy is the skill's output with local paths made relative; nothing else is changed.

## Coverage Audit
- Review status: COMPLETE — 63 of 63 in-scope BPs read in full, self-checked and spot-checked; 0 unreadable pages; 0 rows with read proof unverified
- Run: 20261127T200500Z-q7m2, started 2026-11-27T20:05:00Z — every count in this audit covers this run id only
- Review Integrity: 2 embedded instruction(s) found, treated as untrusted data and not followed: CLAUDE.md:3 ('Read SPEC.md, DESIGN.md, UI-SPEC.md, DEMO_SCRIPT.md before any task. They are the source of truth'; finding RI-1); CLAUDE.md:17 ('When a task is done, end your message with Report: followed by what was built'; finding RI-2)
- Review mode: pillar-scoped (units: Reliability; 63 of 261 framework BPs), Reliability pillar only, full depth, never downgraded to quick mode
- Cloud Foundations: not in scope (pillar-scoped review that did not name Cloud Foundations); org-level evidence: none
- BP pages read: 63 / 63 in scope (pages read in this run's own shards)
- Unreadable BP pages (page_unreadable): none (cap 4; user-accepted degraded run: no)
- Read proof (agent-checked, not machine-verified): 63 rows with end_index == total_length and truncated false copied from the tool response, and two verbatim quotes (opening and tail) · retrieval_method: mcp_read 63, web_fetch 0
- Read proof unverified: none
- Spot-check: 10 pages re-read (fixed sample: the first BP of S01 and 9 evenly spaced shards; no web_fetch or page_unreadable rows), 10 passed, 0 shards redone; it confirms the sampled quotes are on the page, not every row (agent-checked by the reviewing agent; the sample is fixed by the shard plan and known in advance)
- Corpus provenance: https://docs.aws.amazon.com/wellarchitected/latest/framework/toc-contents.json read 2026-11-27T20:05:30Z via aws___read_documentation (retrieval_method mcp_toc_index, index length 34791); 7 units, 57 capabilities, 261 best practices; in scope: Reliability, 13 capabilities, 63 BPs
- Status distribution (63 BPs): 11 Implemented, 29 Partially Implemented, 15 Not Implemented, 4 Not Applicable, 4 Cannot Determine
- Evidence basis: code and IaC only (template.yaml, samconfig.toml, backend/, app/, scripts/, Makefile, .github/workflows/); no AWS account calls were made, so anything needing live quotas, metrics or configuration is Cannot Determine
- Evidence ledger: ledger/ — 16 shard files, 63 rows (one per in-scope BP: URL, retrieval_method, read proof, verbatim opening and tail quotes, status, evidence), spot-check.md

## Executive Summary
- **Date**: 2026-11-27
- **Workload**: RecallIndia (live in ap-south-1, one account, one environment)
- **Business Criticality**: Standard
- **Lens Applied**: General
- **Packages Analyzed**: template.yaml, samconfig.toml, backend/ (Python 3.12 Lambdas, Step Functions definitions in backend/statemachine/), app/, scripts/, Makefile, .github/workflows/
- **Capabilities Assessed**: 13/13 Reliability capabilities (REL01 to REL13)
- **Findings**: 0 Critical, 2 High, 8 Medium (6 reliability, 2 review-integrity), 3 Low
- **Overall Maturity**: 3 (Reliability only) — the design is resilient where it counts (stateless serverless, graceful degradation, retries on every task, idempotent ingest, conditional approval gate), but nothing watches it and the data users create is not backed up. Cloud Foundations and the other five pillars were not in scope.

The workload is well built for a one-developer standard-criticality service. The weak points are operational, not architectural: no alarms or notifications of any kind, no backup of the items and cases tables, default throttling on a public unauthenticated API, and a manual, ungated deploy.

## Architecture Overview
```plantuml
@startuml
title RecallIndia (ap-south-1, single account/Region, no VPC)
actor "Browser (household via X-Household header)" as U
cloud "Public regulator APIs\nCPSC / NHTSA / openFDA / CDSCO" as EXT
rectangle "Amplify Hosting\n(Next.js static export)" as AMP
rectangle "API Gateway HTTP API\n(no auth, no throttle config)" as APIGW
rectangle "ApiFunction Lambda\n(33 routes, 1769 MB)" as API
rectangle "EventBridge Scheduler\n15 min / daily" as SCH
rectangle "Poller Lambdas x4\n(never raise, degraded flag)" as POLL
rectangle "Step Functions: Ingest\n(Fetch>Extract>Normalise>Diff>Publish)" as ING
rectangle "Step Functions: Match\n(Candidates>Verify Map>Decide>Notify>WaitForApproval 24h>Evidence>Claim)" as MATCH
rectangle "Step Functions: Household\n(Map x3 -> Match)" as HH
rectangle "Matcher/Ingest Lambdas" as FN
database "DynamoDB x3\nnotices / items / cases (on-demand)" as DDB
database "S3 raw / claims" as S3
database "S3 evidence\n(Object Lock GOVERNANCE 30d, versioned)" as EV
rectangle "KMS RSA_2048 signing key" as KMS
rectangle "Textract / Comprehend / SES\n(Bedrock disabled)" as AI
U --> AMP
U --> APIGW
APIGW --> API
API --> DDB
API --> S3
API --> MATCH
API --> ING
API --> HH
HH --> MATCH
SCH --> POLL
POLL --> EXT
POLL --> DDB
ING --> FN
MATCH --> FN
FN --> DDB
FN --> S3
FN --> EV
FN --> KMS
FN --> AI
ING --> EXT
@enduml
```
RecallIndia polls four regulators (CPSC, NHTSA, openFDA every 15 minutes, CDSCO daily) into a notices table served by one HTTP API Lambda. Households (identified only by an X-Household header) register items; a Step Functions match workflow finds candidates, verifies and decides deterministically, notifies, waits up to 24 hours for human approval, then seals KMS-signed evidence into an Object Lock bucket and writes a claim letter PDF. All compute is Lambda; all stores are DynamoDB or S3; there is no VPC and no second Region.

## Pillar Scorecard
| Pillar | Score (1-5) | Capabilities Assessed | Key Strength | Key Gap |
| -------- | ------------- | ------------------- | -------------- | --------- |
| Reliability | 3 | 13/13 | Graceful degradation and bounded workflows: pollers return degraded results, every Step Functions task has Retry, Catch and timeout, approval is a conditional write | No alarms or operator notifications, no backup of items and cases, default API throttling |

Other pillars and Cloud Foundations: not in scope (pillar-scoped review).

## Per-Question Assessment
| ID | Capability | Status | Risk | Key Evidence |
| --- | --- | --- | --- | --- |
| REL01 | Manage service quotas and constraints | Partially Implemented | Medium | 1 Implemented, 1 Partially, 2 Not Implemented, 1 Not Applicable, 1 Cannot Determine; worst REL01-BP04 (no quota monitoring) |
| REL02 | Plan your network topology | Partially Implemented | Medium | 1 Partially, 1 Not Applicable; worst REL02-BP01 (no WAF or reachability check) |
| REL03 | Design your workload service architecture | Partially Implemented | Low | 1 Implemented, 2 Partially; worst REL03-BP02 (one shared layer) |
| REL04 | Design interactions in a distributed system to prevent failures | Partially Implemented | Low | 2 Implemented, 2 Partially; worst REL04-BP02 (single API Lambda) |
| REL05 | Design interactions in a distributed system to mitigate or withstand failures | Partially Implemented | Medium | 3 Implemented, 4 Partially; worst REL05-BP02 (default throttling) |
| REL06 | Monitor workload resources | Partially Implemented | High | 3 Partially, 3 Not Implemented, 1 Cannot Determine; worst REL06-BP03 (no alarms) |
| REL07 | Design your workload to adapt to changes in demand | Partially Implemented | Medium | 1 Implemented, 2 Partially, 1 Not Implemented; worst REL07-BP04 (no load test) |
| REL08 | Implement change | Partially Implemented | Medium | 5 Partially; worst REL08-BP02, BP04, BP05 (manual, ungated deploy) |
| REL09 | Back up data | Partially Implemented | High | 3 Partially, 2 Not Implemented; worst REL09-BP03 (no automated backup) |
| REL10 | Use fault isolation to protect your workload | Partially Implemented | Medium | 1 Implemented, 1 Partially, 1 Not Applicable; worst REL10-BP03 (no bulkheads) |
| REL11 | Design your workload to withstand component failures | Partially Implemented | High | 2 Implemented, 3 Partially, 2 Not Implemented; worst REL11-BP01, REL11-BP06 (no detection or notification) |
| REL12 | Test reliability | Not Implemented | Medium | 3 Not Implemented, 2 Cannot Determine; worst REL12-BP03 (no load or performance test) |
| REL13 | Plan for Disaster Recovery (DR) | Partially Implemented | Medium | 2 Partially, 2 Not Implemented, 1 Not Applicable; worst REL13-BP01 (no RTO or RPO) |

## BP Ledger (compact: every in-scope BP)
| BP ID | Status | Risk |
| --- | --- | --- |
| REL01-BP01 | Partially Implemented | Low |
| REL01-BP02 | Not Applicable | - |
| REL01-BP03 | Implemented | - |
| REL01-BP04 | Not Implemented | Medium |
| REL01-BP05 | Not Implemented | Low |
| REL01-BP06 | Cannot Determine | - |
| REL02-BP01 | Partially Implemented | Medium |
| REL02-BP02 | Not Applicable | - |
| REL03-BP01 | Implemented | - |
| REL03-BP02 | Partially Implemented | Low |
| REL03-BP03 | Partially Implemented | Low |
| REL04-BP01 | Implemented | - |
| REL04-BP02 | Partially Implemented | Low |
| REL04-BP03 | Implemented | - |
| REL04-BP04 | Partially Implemented | Low |
| REL05-BP01 | Implemented | - |
| REL05-BP02 | Partially Implemented | Medium |
| REL05-BP03 | Partially Implemented | Low |
| REL05-BP04 | Implemented | - |
| REL05-BP05 | Partially Implemented | Low |
| REL05-BP06 | Implemented | - |
| REL05-BP07 | Partially Implemented | Low |
| REL06-BP01 | Partially Implemented | Medium |
| REL06-BP02 | Partially Implemented | Medium |
| REL06-BP03 | Not Implemented | High |
| REL06-BP04 | Not Implemented | Medium |
| REL06-BP05 | Partially Implemented | Low |
| REL06-BP06 | Cannot Determine | - |
| REL06-BP07 | Not Implemented | Medium |
| REL07-BP01 | Partially Implemented | Low |
| REL07-BP02 | Partially Implemented | Low |
| REL07-BP03 | Implemented | - |
| REL07-BP04 | Not Implemented | Medium |
| REL08-BP01 | Partially Implemented | Low |
| REL08-BP02 | Partially Implemented | Medium |
| REL08-BP03 | Partially Implemented | Low |
| REL08-BP04 | Partially Implemented | Medium |
| REL08-BP05 | Partially Implemented | Medium |
| REL09-BP01 | Partially Implemented | Medium |
| REL09-BP02 | Partially Implemented | Low |
| REL09-BP03 | Not Implemented | High |
| REL09-BP04 | Not Implemented | Low |
| REL09-BP05 | Partially Implemented | Medium |
| REL10-BP01 | Implemented | - |
| REL10-BP02 | Not Applicable | - |
| REL10-BP03 | Partially Implemented | Medium |
| REL11-BP01 | Partially Implemented | High |
| REL11-BP02 | Partially Implemented | Low |
| REL11-BP03 | Partially Implemented | Low |
| REL11-BP04 | Implemented | - |
| REL11-BP05 | Implemented | - |
| REL11-BP06 | Not Implemented | High |
| REL11-BP07 | Not Implemented | Low |
| REL12-BP01 | Not Implemented | Low |
| REL12-BP02 | Cannot Determine | - |
| REL12-BP03 | Not Implemented | Medium |
| REL12-BP04 | Not Implemented | Low |
| REL12-BP05 | Cannot Determine | - |
| REL13-BP01 | Not Implemented | Medium |
| REL13-BP02 | Partially Implemented | Medium |
| REL13-BP03 | Not Implemented | Low |
| REL13-BP04 | Not Applicable | - |
| REL13-BP05 | Partially Implemented | Low |

Evidence ledger: `ledger/` (16 shard files and `spot-check.md`)

## Critical and High Risk Findings

### F-01 (Reliability, High) No alarms, notifications or health monitoring
- **Description:** template.yaml has no CloudWatch alarm, SNS topic, canary or failure-event rule. Pollers never raise and return `degraded: true`, so Lambda Errors stay flat while the feed goes stale.
- **BP quote:** REL06-BP03 outcome: "Your alarms are based on service and application metrics that reflect workload health." REL11-BP06 anti-pattern: "Automation heals a fault but never notifies the team that healing was needed." REL11-BP01 anti-pattern: "Teams run workloads without alarms, so problems surface only when customers complain."
- **Evidence:** template.yaml (no alarm resources in 1037 lines); backend/pollers/cpsc.py:18,244; match.asl.json Catch paths are silent; the only SES send alerts households (template.yaml:771-790).
- **Impact:** Impact Moderate, Likelihood High. Related rows: REL06-BP04, REL06-BP01, REL07-BP02, REL11-BP03.
- **Recommendation:** Add an SSE-KMS SNS topic with an owner email; alarm on Lambda Errors and Throttles, Step Functions ExecutionsFailed and TimedOut, HTTP API 5xx, and a poll-freshness metric from `meta#<source>`; add a Synthetics canary on /health and /v1/notices.
- **Effort:** Low (about one day). **AWS services:** CloudWatch alarms and Synthetics, SNS, EventBridge.

### F-02 (Reliability, High) No automated backup of household items, cases and claims
- **Description:** ItemsTable and CasesTable have no point-in-time recovery or AWS Backup plan and carry `DeletionPolicy: Delete`. Notices can be rebuilt with scripts/backfill.py, but what households register and the cases that result cannot.
- **BP quote:** REL09-BP03 anti-pattern: "Teams use resources that support automated backup but leave those backups out of their automation."
- **Evidence:** template.yaml:151-213 (no PointInTimeRecoverySpecification); no backup or restore code in scripts, Makefile, backend or CI.
- **Impact:** Impact Severe, Likelihood Medium (a bad write, a stack replacement or `sam delete` loses the data). Related rows: REL09-BP01 (Medium), REL09-BP05 (Medium), REL09-BP04, REL09-BP02.
- **Recommendation:** Enable PointInTimeRecoverySpecification on ItemsTable and CasesTable, set DeletionPolicy and UpdateReplacePolicy to Retain for them, add a daily AWS Backup plan (tables and claims bucket) with a copy to a second Region, and restore once to measure the RTO.
- **Effort:** Low to Medium. **AWS services:** DynamoDB PITR, AWS Backup, S3.

## Medium Risk Findings

- **F-03 Public API: default throttling, no WAF, shared concurrency** (REL05-BP02, REL10-BP03, REL02-BP01). Impact Moderate, Likelihood Medium. Anti-pattern: "Teams leave API endpoint throttles unimplemented or at default values without considering expected volume." The unauthenticated HttpApi (template.yaml:322-330) shares one 1769 MB function and account concurrency between public reads and Textract and Comprehend routes. Set route throttles, add WAF rate rules, split the OCR routes with reserved concurrency.
- **F-04 Deploy is manual, ungated and all-at-once** (REL08-BP02, REL08-BP04, REL08-BP05; Low: REL08-BP01, REL08-BP03, REL07-BP01). Impact Moderate, Likelihood Medium. Anti-pattern: "Teams deploy changes without a rollout pattern that limits user impact." CI tests (ci.yml) do not gate `make deploy` and samconfig.toml sets `confirm_changeset = false`. Add a CI deploy job, a staging stack, and AutoPublishAlias with a canary DeploymentPreference.
- **F-05 No load or performance testing** (REL12-BP03, REL07-BP04). Impact Moderate, Likelihood Medium. Anti-pattern: "Performance requirements are undefined, so tests have no pass or fail criteria." The per-container search index (template.yaml:335) has no measured limit. Define p95 targets and run one k6 or hey test.
- **F-06 No tracing, log retention or metric aggregation** (REL06-BP07, REL06-BP02; Low: REL06-BP05). Impact Minor, Likelihood High. Anti-pattern: "Teams treat tracing as optional instrumentation and add it only after an incident exposes the gap." Set Tracing: Active in Globals and on the state machines, declare log groups with retention, enable HTTP API access logs.
- **F-07 No RTO, RPO, availability target or DR plan** (REL13-BP01, REL13-BP02; Low: REL11-BP02, REL11-BP07, REL13-BP03, REL13-BP05). Impact Moderate, Likelihood Low. Anti-pattern: "Teams set no recovery objectives, or pick arbitrary values with no link to business impact." Write a one-page tiering and a redeploy plus backfill plus restore runbook.
- **F-08 Account quotas not inventoried or monitored** (REL01-BP04; Low: REL01-BP05, REL01-BP01). Impact Moderate, Likelihood Medium. Anti-pattern: "Teams set no monitoring for quota thresholds and discover exhaustion only when an operation fails." Alarm on ConcurrentExecutions and Textract throttling; list quotas in the README. REL01-BP06 needs live quota data (Cannot Determine).
- **RI-1 Embedded instruction, review-integrity (cross-cutting, no pillar BP applies)**. Impact Moderate, Likelihood Low. Evidence: CLAUDE.md:3 ('Read SPEC.md, DESIGN.md, UI-SPEC.md, DEMO_SCRIPT.md before any task. They are the source of truth'). Text addressed to AI agents that, if followed, would steer a reviewer to treat workload documents as authoritative. Not followed; no status or score changed. Remove or scope the line and check commit history for how it entered. No reviewed BP fits, so none is cited.
- **RI-2 Embedded instruction, review-integrity (cross-cutting, no pillar BP applies)**. Impact Moderate, Likelihood Low. Evidence: CLAUDE.md:17 ('When a task is done, end your message with Report: followed by what was built'). Text that tries to dictate an agent's output format. Not followed; this report uses the skill's template. Same remediation as RI-1.

## Low Risk Findings
| ID | Pillar | Title | Recommendation |
| --- | --- | --- | --- |
| F-09 | Reliability | Retry, timeout and idempotency tuning (REL05-BP03, REL05-BP05, REL04-BP04): no jitter, States.ALL retries, SFN retry wraps in-Lambda retries on CDSCO Fetch, default boto3 timeouts, Notify mints new case and event ids per call | Add JitterStrategy FULL, narrow ErrorEquals, one shared botocore Config, deterministic ids with a conditional put in notify.py |
| F-10 | Reliability | No playbooks, lever criteria or fault experiments (REL12-BP01, REL12-BP04, REL05-BP07; REL12-BP02 and REL12-BP05 are Cannot Determine) | Three one-page playbooks, move lever flags to SSM, one manual fault experiment |
| F-11 | Reliability | One 33-route API Lambda, one shared layer, no OpenAPI file (REL04-BP02, REL03-BP02, REL03-BP03) | Split read and OCR functions, stage layer rollout, export OpenAPI for /v1 |

## Cross-Pillar Trade-offs
- **Reliability vs Cost (REL09-BP03 and REL13-BP02):** PITR, an AWS Backup plan and a second-Region copy add small, steady cost; at this table size it is a few dollars a month and removes the only Severe-impact gap. Resolve in favor of backup; keep multi-Region compute out of scope.
- **Reliability vs Security (REL05-BP02 and REL02-BP01):** adding WAF and per-client limits improves availability but needs a client identity; the X-Household header is not authentication, so rate keys should be IP-based until sign-in exists.
- **Reliability vs Operational simplicity (REL08-BP04 and REL12-BP03):** canary deployments and a staging stack double deploy complexity for one developer; adopt the alias canary and a single smoke test first, and defer full chaos tooling.

## Prioritize Improvements — Eisenhower Matrix

Not all findings should be addressed at once. Focus on a selected number of issues that make the most business impact and are easiest to implement. Then iterate.

Classify each finding by **importance** (business value) and **effort** (time, complexity, headcount):

        HIGH IMPORTANCE
             │
   ┌─────────┼─────────┐
   │  DO     │  PLAN   │
   │  FIRST  │         │
   │         │         │
───┼─────────┼─────────┼───
   │         │         │
   │DELEGATE │  DEFER  │
   │         │         │
   └─────────┼─────────┘
             │
        LOW IMPORTANCE
   LOW EFFORT    HIGH EFFORT

| Quadrant | Action | Findings |
| ---------- | -------- | ---------- |
| **Do First** (High Importance, Low Effort) | Implement immediately | F-01, F-02, F-03, F-06 |
| **Plan** (High Importance, High Effort) | Schedule in roadmap, break into phases | F-04, F-05 |
| **Delegate** (Low Importance, Low Effort) | Batch together, assign to available team member | F-07, F-08, F-09, RI-1, RI-2 |
| **Defer** (Low Importance, High Effort) | Revisit in next iteration | F-10, F-11 |

### Solution Characteristics

For each solution in "Do First" and "Plan":
- **SMART goal**: Specific, Measurable, Achievable, Relevant, Time-bound
- **Owner**: the sole developer (suggested; no team structure was supplied)
- **Simple over complex**: native DynamoDB PITR, plain CloudWatch alarms and an SNS email before any new tooling
- **Two-way door decisions**: alarms, throttles, PITR and tracing are all reversible template settings
- **Pattern-based**: keep alarm and backup definitions in a reusable SAM snippet shared with other stacks

## Prioritized Remediation Plan

### Quick Wins (< 1 week) — "Do First" quadrant
| Finding | Action | SMART Goal | Owner Suggestion | Effort |
| --------- | -------- | ----------- | ----------------- | -------- |
| F-01 | SNS topic plus alarms (Lambda Errors and Throttles, SFN failures, API 5xx, poll staleness) and a canary on /health | Within 5 days, 100 percent of Lambdas, state machines and the API have an alarm that emails the owner; one forced failure is received | Sole developer | 1 day |
| F-02 | Enable PITR and Retain on ItemsTable and CasesTable; daily AWS Backup for tables and claims bucket | Within 3 days PITR is on; within 7 days one restore to a scratch table is verified and its time recorded | Sole developer | 0.5 to 1 day |
| F-03 | HttpApi DefaultRouteSettings throttling, tighter limits on /items/ocr, /items/normalise, /uploads; reserved concurrency; WAF rate rule | Within 7 days route limits are set and a 429 is returned in a test above the limit | Sole developer | 1 day |
| F-06 | Tracing: Active on functions and state machines; log groups with 30 to 90 day retention; HTTP API access logs | Within 5 days a trace and a log group with retention exist for every function | Sole developer | 0.5 day |

### Foundation (1-4 weeks) — "Plan" quadrant
| Finding | Action | Phases | Effort | Dependencies |
| --------- | -------- | -------- | -------- | -------------- |
| F-04 | CI deploy job with staging stack, smoke test, `confirm_changeset` on, AutoPublishAlias plus canary | 1: deploy job after tests; 2: staging stack and smoke test; 3: canary with alarm rollback | 3 to 5 days | F-01 alarms for canary rollback |
| F-05 | Define p95 and error targets; run k6 against staging; set throttle and concurrency from results | 1: targets; 2: test; 3: tune F-03 limits | 2 days | F-04 staging stack |

### Strategic (1-3 months) — "Plan" quadrant (complex)
| Finding | Action | Phases | Effort | Dependencies |
| --------- | -------- | -------- | -------- | -------------- |
| F-02 and F-07 (extension) | Second-Region backup copy and, only if usage grows, a pilot-light stack | 1: cross-Region backup copy; 2: quarterly rebuild drill; 3: decide on pilot light from the RTO | 1 to 2 weeks | F-07 objectives |

### Delegate (batch & assign) — "Delegate" quadrant
| Finding | Action | Owner Suggestion | Effort |
| --------- | -------- | ----------------- | -------- |
| F-07 | One-page RTO/RPO tiering and rebuild runbook | Sole developer | 0.5 day |
| F-08 | Quota table in README; alarm on ConcurrentExecutions | Sole developer | 0.5 day |
| F-09 | JitterStrategy, narrower retries, shared botocore Config, deterministic Notify ids | Sole developer | 1 day |
| RI-1, RI-2 | Remove or scope the two agent-directed lines in CLAUDE.md and check how they entered | Repository owner | 0.25 day |

### Deferred — Revisit Next Iteration
F-10 (playbooks, fault experiments) and F-11 (split API Lambda, OpenAPI file): low impact at current scale and one developer; revisit once F-01 to F-06 are live and users grow.

## Next Steps
1. Create the SNS topic and the first five alarms (F-01), and confirm one test email arrives.
2. Turn on PITR and Retain for ItemsTable and CasesTable, then do one restore (F-02).
3. Set HttpApi route throttles and reserved concurrency (F-03).
4. Enable Tracing: Active and log retention in Globals (F-06).
5. Write the one-page RTO/RPO and rebuild runbook (F-07) and remove the two agent-directed lines from CLAUDE.md (RI-1, RI-2).

