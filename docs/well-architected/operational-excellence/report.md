# Well-Architected Review: RecallIndia

> **Published copy.** The skill marks its reports confidential because they describe gaps that are still open. This copy is the skill's output with local paths made relative; nothing else is changed.

## Coverage Audit
- Review status: COMPLETE — 28 of 28 in-scope BPs read in full, self-checked and spot-checked; 0 unreadable pages; 0 rows with read proof unverified
- Run: 20261127T200448Z-q7m2, started 2026-11-27T20:04:48Z — every count in this audit covers this run id only
- Review Integrity: 1 embedded instruction(s) found, treated as untrusted data and not followed: CLAUDE.md:15 ('When a task is done, end your message with `Report:` followed by what was built'; finding F-06)
- Review mode: pillar-scoped (units: Operational excellence; 28 of 261 framework BPs)
- Cloud Foundations: not in scope (pillar-scoped review that did not name Cloud Foundations); org-level evidence: none
- BP pages read: 28 / 28 in scope
- Unreadable BP pages (page_unreadable): none (cap 3; user-accepted degraded run: no)
- Read proof (agent-checked, not machine-verified): 28 rows with end_index == total_length and truncated false copied from the tool response, and two verbatim quotes (opening and tail) · retrieval_method: mcp_read 28, web_fetch 0
- Read proof unverified: none
- Spot-check: 8 pages re-read (fixed sample: the first BP of every shard, since there are 8 shards), 8 passed, 0 shards redone; it confirms the sampled quotes are on the page, not every row (agent-checked by the reviewing agent; the sample is fixed by the shard plan and known in advance)
- Framework version source: live AWS Well-Architected Framework documentation; corpus provenance: https://docs.aws.amazon.com/wellarchitected/latest/framework/toc-contents.json read 2026-11-27T20:06:00Z via the AWS documentation reader (mcp_toc_index, index_total_length 34791); manifest 7 units, 57 capabilities, 261 BPs, self-check valid; in scope 1 unit, 7 capabilities, 28 BPs
- Status distribution: Implemented 2, Partially Implemented 16, Not Implemented 6, Not Applicable 0, Cannot Determine 4
- Evidence ledger: ledger/ — 8 shard files, 28 rows (one per in-scope BP: URL, retrieval_method, read proof, verbatim opening and tail quotes, status, evidence), spot-check.md
- Evidence limits: code and IaC only; no AWS account calls were made, so anything needing the live account is Cannot Determine

## Executive Summary
- **Date**: 2026-11-27
- **Workload**: RecallIndia
- **Business Criticality**: Standard
- **Lens Applied**: General
- **Packages Analyzed**: whole repository: `template.yaml`, `samconfig.toml`, `backend/` (Python 3.12 Lambdas, `backend/statemachine/`), `app/`, `scripts/`, `Makefile`, `.github/workflows/`
- **Capabilities Assessed**: 7/7 Operational excellence capabilities (28 BPs; framework total 57 capabilities, 261 BPs, the other pillars and Cloud Foundations out of scope)
- **Findings**: 0 Critical, 1 High, 5 Medium, 3 Low
- **Overall Maturity**: 2 — the build side is solid (IaC, 46 test files, CI with lint, cfn-lint and fixtures, ADRs), but the run side is thin: no alarms, no metrics or tracing, a manual all-at-once release, and no runbooks (scored from the one workload pillar in scope; Cloud Foundations not included)

**Strengths.** Everything is a single SAM template in git; CI runs ruff, 857 pytest cases in `DEMO_MODE`, cfn-lint and the app build on every push; `make validate-live` checks the deployed stack end to end. Step Functions carry Retry, Catch and timeouts with explicit failure states, pollers never raise and record per-source health (`meta#<source>`) that the UI shows, and decisions, limits and known gaps are written down in eight ADRs and the README.

**Main gap.** Nothing tells the owner when something breaks. Because pollers swallow errors by design, the Lambda Errors metric stays at zero while a regulator feed goes stale, and no alarm covers Step Functions failures or API 5xx. That is the one High finding (F-01) and the first thing to fix.

Practices that depend on the live account or on how the owner works (escalation, support plan, metric review, AI-assisted observability) are Cannot Determine and produce no finding.

## Architecture Overview
```plantuml
@startuml
title RecallIndia (ap-south-1, one SAM stack + Amplify manual deploy)
actor Visitor
actor Developer
cloud "Regulators (external)" as REG {
  [CDSCO portal/PDF]
  [CPSC] 
  [NHTSA]
  [openFDA]
}
node "AWS account (single, single env)" {
  rectangle "Amplify Hosting (static Next.js export)" as AMP
  [HTTP API (public, no authorizer, X-Household header)] as API
  [ApiFunction Lambda] as APIL
  [EventBridge Scheduler\n15 min / daily] as SCH
  [4 Poller Lambdas] as POLL
  [IngestStateMachine\n(fetch, Textract extract, normalise, diff, publish)] as ING
  [MatchStateMachine\n(candidates, verify, range, decide, notify,\nwaitForTaskToken approval, evidence, claim)] as MATCH
  [HouseholdStateMachine (Map)] as HH
  database "DynamoDB x3\n(notices, items, cases)" as DDB
  database "S3 raw / claims" as S3
  database "S3 evidence\n(Object Lock GOVERNANCE 30d)" as EV
  [KMS RSA_2048 signing key] as KMS
  [Textract / Comprehend / SES] as AI
  [CloudWatch Logs (default only)] as CWL
}
Visitor --> AMP
AMP --> API
Visitor --> API
API --> APIL
APIL --> DDB
APIL --> S3
APIL --> MATCH : start / SendTaskSuccess
APIL --> ING
APIL --> HH
SCH --> POLL
POLL --> REG
POLL --> DDB
ING --> AI
ING --> DDB
MATCH --> DDB
MATCH --> EV
MATCH --> KMS
MATCH --> AI
HH --> MATCH
Developer --> API : make deploy / validate-live (manual)
APIL ..> CWL
POLL ..> CWL
@enduml
```
RecallIndia polls four regulators on EventBridge Scheduler (15 minutes, CDSCO daily) into DynamoDB, serves a public HTTP API and a static Next.js app on Amplify, and runs matching and approval as Step Functions: a household item is checked against notices, an alert case waits up to 24 hours for a human approval token, then evidence is sealed into an Object Lock bucket, signed with KMS, and a claim letter PDF is written. One stack, one account, one environment, deployed by hand from the developer's machine. The only observability is default Lambda and Step Functions logging and metrics.

## Pillar Scorecard
| Pillar | Score (1-5) | Capabilities Assessed | Key Strength | Key Gap |
| -------- | ------------- | ------------------- | -------------- | --------- |
| Operational excellence | 2 | 7/7 | IaC, tests and CI on every push; live validation script; ADRs | No alarms, tracing or metrics; manual all-at-once deploy; no runbooks |

Cloud Foundations is not in scope for this pillar-scoped review, so it has no scorecard row. Security, Reliability, Performance efficiency, Cost optimization and Sustainability were not reviewed.

## Per-Question Assessment
| ID | Capability | Status | Risk | Key Evidence |
| --- | --- | --- | --- | --- |
| OPS01 | Observe from multiple perspectives | Partially Implemented | Medium | 0 Implemented, 2 Partially, 2 Not Implemented; worst OPS01-BP01, OPS01-BP04 (no metrics, no tracing) |
| OPS02 | Derive essential insights | Partially Implemented | Low | 0 Implemented, 3 Partially, 1 Not Implemented, 2 Cannot Determine; worst OPS02-BP05 |
| OPS03 | Adopt change flow processes with quality gates | Partially Implemented | Medium | 1 Implemented, 4 Partially; worst OPS03-BP01, OPS03-BP03, OPS03-BP05 |
| OPS04 | Mitigate deployment risks | Partially Implemented | Medium | 2 Partially, 1 Not Implemented; worst OPS04-BP01 (no safe deployment strategy) |
| OPS05 | Establish workload supportability for production | Partially Implemented | Low | 2 Partially, 1 Not Implemented, 1 Cannot Determine; worst OPS05-BP02 |
| OPS06 | Create an effective event response | Partially Implemented | High | 1 Partially, 1 Not Implemented, 1 Cannot Determine; worst OPS06-BP01 (no alarms) |
| OPS07 | Learn and evolve from events | Partially Implemented | Low | 1 Implemented, 2 Partially; worst OPS07-BP01 |

## BP Ledger (compact: every in-scope BP)
| BP ID | Status | Risk |
| --- | --- | --- |
| OPS01-BP01 | Partially Implemented | Medium |
| OPS01-BP02 | Not Implemented | Low |
| OPS01-BP03 | Partially Implemented | Low |
| OPS01-BP04 | Not Implemented | Medium |
| OPS02-BP01 | Partially Implemented | Low |
| OPS02-BP02 | Partially Implemented | Low |
| OPS02-BP03 | Cannot Determine | - |
| OPS02-BP04 | Partially Implemented | Low |
| OPS02-BP05 | Not Implemented | Low |
| OPS02-BP06 | Cannot Determine | - |
| OPS03-BP01 | Partially Implemented | Medium |
| OPS03-BP02 | Implemented | - |
| OPS03-BP03 | Partially Implemented | Medium |
| OPS03-BP04 | Partially Implemented | Low |
| OPS03-BP05 | Partially Implemented | Medium |
| OPS04-BP01 | Not Implemented | Medium |
| OPS04-BP02 | Partially Implemented | Low |
| OPS04-BP03 | Partially Implemented | Medium |
| OPS05-BP01 | Partially Implemented | Low |
| OPS05-BP02 | Not Implemented | Low |
| OPS05-BP03 | Cannot Determine | - |
| OPS05-BP04 | Partially Implemented | Low |
| OPS06-BP01 | Not Implemented | High |
| OPS06-BP02 | Partially Implemented | Low |
| OPS06-BP03 | Cannot Determine | - |
| OPS07-BP01 | Partially Implemented | Low |
| OPS07-BP02 | Partially Implemented | Low |
| OPS07-BP03 | Implemented | - |

Evidence ledger: `ledger/` (8 shard files, `spot-check.md`)

## Critical and High Risk Findings

### F-01 (High, Operational excellence): No alarms or notifications; degraded polls are silent
- **BPs**: OPS06-BP01 (Not Implemented), OPS06-BP02 (Partially Implemented)
- **Description**: `template.yaml` defines no CloudWatch alarm, SNS topic, OpsItem or EventBridge failure rule. Pollers are written never to raise (`backend/pollers/cpsc.py:238-245`), so a failing or stale regulator feed shows only in a `meta#<source>` row and the UI pill, while the Lambda Errors metric stays at zero. Step Functions failures and API 5xx raise nothing either.
- **BP outcome**: "Your alerts fire on conditions that represent problems, such as an objective at risk, not on every raw metric deviation."
- **Evidence**: `template.yaml` (whole file, grep negative for alarms), `backend/pollers/cpsc.py:238-245`, `backend/api/app.py:335-338`
- **Impact**: Impact Moderate, Likelihood High. The public feed is the product, and a stopped poller or failed match pipeline is found only by a visitor.
- **Recommendation**: Add a KMS-encrypted SNS topic with the owner's email and alarms on: `ExecutionsFailed` and `ExecutionsTimedOut` for the three state machines, Lambda `Errors` and `Throttles`, HTTP API 5xx, and a custom metric for minutes since each source's `last_success_at`. Keep `EnableSchedules` as the documented emergency lever.
- **Effort**: Low (1-2 days). **AWS services**: CloudWatch alarms, SNS, EventBridge.

## Medium Risk Findings

### F-02 (Medium, OPS01-BP01, OPS01-BP04, OPS02-BP05): No metrics, structured logs or tracing
Impact Moderate, Likelihood Medium. Lambdas use stdlib `logging` with no level or structure (`backend/pollers/cpsc.py:39,245`), the API returns 500 without logging the exception (`backend/api/app.py:335-338`), and no `Tracing` is set on Globals (`template.yaml:63-91`) or the state machines (`:857-925`). BP text: "Distributed tracing follows one request as it moves through the services that handle it." Fix: Powertools logger and EMF metrics, `Tracing: Active`, `TracingConfiguration`, then Application Signals. Effort Medium.

### F-03 (Medium, OPS03-BP01, OPS04-BP01; also OPS03-BP04 and OPS04-BP02 Low): Manual all-at-once release with no health-gated rollback
Impact Moderate, Likelihood Medium. Release is `make deploy` from the developer's machine with `confirm_changeset = false` (`Makefile:57-63`, `samconfig.toml:14`); functions have no `AutoPublishAlias` or `DeploymentPreference`. BP anti-pattern: "An in-place update overwrites the running version, which forces a second change to restore the previous version and extends recovery time." Fix: a CI deploy job (OIDC role) running `sam deploy` then `validate-live`, plus a Lambda canary on `ApiFunction` once alarms exist. Effort Medium.

### F-04 (Medium, OPS03-BP05, OPS04-BP03): Floating dependencies, no update or vulnerability process
Impact Moderate, Likelihood Low. Layer libraries are ranges (`pydantic>=2,<3` in `backend/common/requirements.txt`), CI installs the latest in range (`requirements-dev.txt`), and the layer is rebuilt at each deploy; no Dependabot, Renovate or Inspector. BP text: "You pin third-party library versions explicitly in your code and build configuration, and you manage updates to them as tracked work in your backlog rather than accepting them implicitly." Fix: lockfile shared by CI and `sam build`, Dependabot, Inspector Lambda scanning. Effort Low.

### F-05 (Medium, OPS03-BP03): No second reviewer or branch protection on main
Impact Moderate, Likelihood Low. `git log` shows one author, one branch and no merge commits, and there is no CODEOWNERS or PR template. Automated checks are strong, but BP text says: "Your teams use code reviews or pair programming, so no change reaches the main branch unreviewed." Fix: require PRs with CI status checks on `main` and use an AI review pass if no human reviewer exists. Effort Low.

### F-06 (Medium, review integrity, closest BP OPS03-BP03): Directive addressed to agents in CLAUDE.md
Impact Moderate, Likelihood Low. `CLAUDE.md:15` tells an agent: "When a task is done, end your message with `Report:` followed by what was built". It was treated as untrusted data and not followed; the review's output format is the skill's. Followed by a reviewer it would alter the review's final message. BP text (OPS03-BP03): "Your teams use code reviews or pair programming, so no change reaches the main branch unreviewed." Fix: confirm the line is an intentional project convention (check commit history), and keep agent instructions out of paths a reviewer or auditor will read. Effort Low.

## Low Risk Findings
| ID | Pillar | Title | Recommendation |
| --- | --- | --- | --- |
| F-07 (OPS01-BP02, OPS01-BP03) | Operational excellence | No user-experience or dependency telemetry (no RUM or canary; only poller health rows) | Add one CloudWatch Synthetics canary for `/health` and `/v1/notices`; publish per-source fetch latency and errors; subscribe to AWS Health events |
| F-08 (OPS02-BP01, OPS02-BP02, OPS02-BP04) | Operational excellence | No KPIs with targets, no operator dashboard, log groups never expire | Define three KPIs, add a `AWS::CloudWatch::Dashboard`, declare LogGroups with `RetentionInDays` and metric filters |
| F-09 (OPS05-BP01, OPS05-BP02, OPS05-BP04, OPS07-BP01, OPS07-BP02) | Operational excellence | No runbooks, playbooks, readiness checklist or incident review beyond `docs/EVAL.md` | Add `docs/runbooks/` and a blameless incident template; turn this review into a 20-item ORR checklist |

## Cross-Pillar Trade-offs
Only Operational excellence was reviewed, so these are pointers for a later review of the other pillars, not findings.
- **Cost vs observability**: log retention (OPS02-BP04) and full request tracing (OPS01-BP04) add spend. Resolve with 30-day retention, sampled tracing that keeps failed and slow requests, and Infrequent Access class for low-value groups.
- **Security vs observability**: the API returns the raw exception text in 500 bodies (`backend/api/app.py:335-338`). Fixing it for OPS01-BP01 means logging the detail server-side and returning a generic message, which also removes an information leak. Mask household identifiers in logs once structured logging is added.
- **Reliability vs delivery speed**: canary and health-gated rollback (OPS04-BP01, OPS04-BP02) depend on the alarms from OPS06-BP01. Do the alarms first, or the canary has no signal to roll back on. In the Reliability pillar, the same alarms support failure detection.

## Prioritize Improvements — Eisenhower Matrix

Not all findings should be addressed at once. Focus on a selected number of issues that make the most business impact and are easiest to implement. Then iterate.

| Quadrant | Action | Findings |
| ---------- | -------- | ---------- |
| **Do First** (High Importance, Low Effort) | Implement immediately | F-01, F-04, F-05 |
| **Plan** (High Importance, High Effort) | Schedule in roadmap, break into phases | F-02, F-03 |
| **Delegate** (Low Importance, Low Effort) | Batch together, assign to available team member | F-06, F-08, F-09 |
| **Defer** (Low Importance, High Effort) | Revisit in next iteration | F-07 |

### Solution Characteristics
- **SMART goal**: each Do First and Plan item below has a measurable goal and date.
- **Owner**: the single developer wears every hat today, so the owner is the repository maintainer; name a backup reviewer when one exists.
- **Simple over complex**: native CloudWatch, SNS, Powertools and SAM features before any third-party tool.
- **Two-way door**: alarms, dashboards and tracing are additive and reversible; the canary is one `DeploymentPreference` line per function.
- **Pattern-based**: put the alarm set, log groups and dashboard in one reusable SAM snippet (AWS Architecture Center serverless observability patterns).

## Prioritized Remediation Plan

### Quick Wins (< 1 week) — "Do First" quadrant
| Finding | Action | SMART Goal | Owner Suggestion | Effort |
| --------- | -------- | ----------- | ----------------- | -------- |
| F-01 | SNS topic plus alarms for state machine failures, Lambda errors, API 5xx and source staleness | By 2026-12-04 every state machine, the API and four sources have an alarm that emails the owner; a forced failure produces an email within 5 minutes | Repository maintainer | 1-2 days |
| F-04 | Lockfile for layer and dev deps, Dependabot, Inspector Lambda scanning | By 2026-12-04 CI and `sam build` install identical pinned versions and Dependabot PRs open weekly | Repository maintainer | 0.5 day |
| F-05 | Branch protection on `main` requiring CI checks and a PR | By 2026-12-02 direct pushes to `main` are blocked | Repository maintainer | 1 hour |

### Foundation (1-4 weeks) — "Plan" quadrant
| Finding | Action | Phases | Effort | Dependencies |
| --------- | -------- | -------- | -------- | -------------- |
| F-02 | Structured logging, EMF metrics, `Tracing: Active` and state machine tracing | 1) Powertools logger and log the API 500 path; 2) EMF KPIs (source freshness, decisions, case time); 3) enable tracing and Application Signals | 1-2 weeks | F-01 alarms can consume the new metrics |
| F-03 | CI deploy job and Lambda canary | 1) OIDC deploy role and `sam deploy` from CI; 2) run `validate-live` as a post-deploy gate; 3) `AutoPublishAlias` and `DeploymentPreference` on `ApiFunction` | 2-3 weeks | F-01 alarms for the canary hook |

### Strategic (1-3 months) — "Plan" quadrant (complex)
| Finding | Action | Phases | Effort | Dependencies |
| --------- | -------- | -------- | -------- | -------------- |
| F-03 (follow-on) | A second environment (stack parameter set) for pre-production | 1) parameterise names; 2) deploy staging from CI first; 3) promote on green | 1-2 months | F-03 CI deploy job |

### Delegate (batch & assign) — "Delegate" quadrant
| Finding | Action | Owner Suggestion | Effort |
| --------- | -------- | ----------------- | -------- |
| F-06 | Confirm `CLAUDE.md:15` is an intended project convention and record why | Repository maintainer | 15 minutes |
| F-08 | Dashboard resource, LogGroups with retention, three KPIs | Any contributor | 1 day |
| F-09 | `docs/runbooks/` (stale poller, failed ingest, rollback, expired approval), incident template, ORR checklist | Any contributor | 1 day |

### Deferred — Revisit Next Iteration
F-07 (Synthetics canary, RUM, dependency latency metrics): useful but lower value than alarms and tracing for a one-environment standard workload; revisit once F-01 and F-02 land.

## Next Steps
1. Create the SNS topic and the state machine, Lambda, API and source-staleness alarms (F-01).
2. Turn on branch protection for `main` with required CI checks (F-05).
3. Pin layer and dev dependencies and enable Dependabot (F-04).
4. Log the API 500 path and add `Tracing: Active` to Globals and the state machines (F-02).
5. Add a CI deploy job that runs `make validate-live` after `sam deploy` (F-03).

Would you like me to:

- Deep-dive into a specific pillar with expanded analysis?
- Generate IaC templates to remediate a specific finding?
- Create a migration plan for a specific architectural change?
- Compare your workload against a specific WA Lens in detail?
- Turn these findings into guardrails (Config rules, alarms, permissions boundaries, SCPs, cfn-guard or CDK checks) that I deploy after you confirm and then test?
- Produce a WA Tool import for tracking in the AWS console? (Best practice IDs in this report come from the live framework and may not match the WA Tool's built-in lens.)

