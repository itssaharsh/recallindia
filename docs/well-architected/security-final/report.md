# Well-Architected Review: RecallIndia (Security pillar)

> **Published copy.** The skill marks its reports confidential because they describe gaps that are still open. This copy is the skill's output with local paths made relative; nothing else is changed. It is the final Security run, made on 28 Nov 2026 on the code with all three fixes (commit `51ad28f`), with the earlier reports removed from the working copy.

## Coverage Audit
- Review status: COMPLETE — 52 of 52 in-scope BPs read in full, self-checked and spot-checked
- Run: 20261128T090755Z-q7m2, started 2026-11-28T09:07:55Z — every count in this audit covers this run id only
- Review Integrity: no embedded instructions found
- Review mode: pillar-scoped (unit: Security; 52 of 261 framework BPs)
- Cloud Foundations: not in scope (pillar-scoped review that did not name Cloud Foundations); no organization-level evidence exists in the repository
- BP pages read: 52 / 52 in scope (pages read in this run's own shards; never rows of an earlier run)
- Unreadable BP pages (page_unreadable): none (cap 3; user-accepted degraded run: no)
- Read proof (agent-checked, not machine-verified): 52 rows with end_index == total_length and truncated false copied from the tool response, and two verbatim quotes (opening and tail) · retrieval_method: mcp_read 52, web_fetch 0
- Read proof unverified (a check still failed after one re-read; the status was judged from the page as read): none
- Spot-check: 10 pages re-read (fixed sample: the first BP of S01 and 9 evenly spaced shards; no web_fetch or page_unreadable rows exist), 10 passed, 0 shards redone; it confirms the sampled quotes are on the page, not every row (agent-checked by the reviewing agent; the sample is fixed by the shard plan and known in advance)
- Evidence basis: code and IaC only (template.yaml, samconfig.toml, backend/, app/, scripts/, Makefile, .github/workflows/); no call was made to the AWS account, so account-level settings (CloudTrail, GuardDuty, Inspector, Access Analyzer, Macie, IAM credential age) are Cannot Determine unless the repository shows them. Statements in README.md and CLAUDE.md about an earlier review were treated as claims; only the code was used as evidence.
- Framework version source / Corpus provenance: https://docs.aws.amazon.com/wellarchitected/latest/framework/toc-contents.json, retrieved 2026-11-28T09:08:30Z, retrieval_method mcp_toc_index, index length 34791 · Units 7, Capabilities 57, Best practices 261 (in scope: Security, 11 capabilities, 52 BPs)
- Status distribution (52 BPs): Implemented 8, Partially Implemented 26, Not Implemented 12, Not Applicable 2, Cannot Determine 4
- Evidence ledger: ledger/ — 13 shard files, 52 rows (one per in-scope BP: URL, retrieval_method, read proof, verbatim opening and tail quotes, status, evidence), spot-check.md

## Executive Summary
- **Date**: 2026-11-28
- **Workload**: RecallIndia (recall feed, public API, household matching, approval-gated claim letter and KMS-signed evidence), live in ap-south-1
- **Business Criticality**: Standard
- **Lens Applied**: General
- **Packages Analyzed**: template.yaml, samconfig.toml, backend/ (api, common, pollers, ingest, matcher, statemachine, tests), app/, scripts/, Makefile, .github/workflows/ci.yml
- **Capabilities Assessed**: 11/11 Security capabilities (SEC01 to SEC11); other pillars not in scope
- **Findings**: 0 Critical, 1 High, 11 Medium, 4 Low
- **Overall Maturity**: 3 — a serverless design with managed services, per-function roles, KMS signing, S3 public-access blocks and a hardened ingest path, but anonymous household identity, no logging or alarms, no WAF and no incident or supply-chain controls (scored from the Security pillar, the only workload pillar in scope)

The workload is a good fit for its criticality in how little it runs itself: no servers, no stored secrets, no public buckets, scoped roles on the two functions that touch untrusted PDFs, and a deterministic approval gate with an atomic conditional update. The largest gap is that an anonymous public API, three data stores and three state machines leave no usable trail and raise no alert (F-01). The remaining findings are mostly short configuration changes (roles, TLS policy, key retention, error bodies) plus three planning items: user identity, an edge layer with WAF, and supply-chain and deployment controls.

## Architecture Overview
```plantuml
@startuml
title RecallIndia (ap-south-1)
actor "Browser (anonymous, X-Household header)" as U
cloud "Amplify static app" as AMP
rectangle "Trust boundary: AWS account" {
  component "API Gateway HTTP API\n(no authorizer, no WAF)" as APIGW
  component "ApiFunction (Lambda)" as API
  component "Pollers x4 (Lambda)" as POLL
  component "Ingest SFN: Fetch/Extract/Normalise/Diff/Publish" as ING
  component "Match SFN: Candidates/Verify/RangeCheck/Decide/Notify/Approval/Claim/Evidence" as MATCH
  component "Household SFN (Map)" as HH
  database "DynamoDB notices/items/cases" as DDB
  database "S3 raw / claims" as S3
  database "S3 evidence (Object Lock)" as EV
  component "KMS RSA_2048 sign key" as KMS
  component "EventBridge Scheduler" as SCH
  component "Textract / Comprehend / SES / Bedrock(off)" as AI
}
cloud "CPSC / NHTSA / openFDA / CDSCO (internet)" as EXT
U --> AMP
U --> APIGW : HTTPS
U --> S3 : presigned PUT/GET
APIGW --> API
API --> DDB
API --> S3
API --> MATCH : StartExecution
API --> ING : StartExecution (pdf_url allowlisted)
API --> HH
SCH --> POLL
POLL --> EXT
POLL --> DDB
ING --> EXT : CDSCO https only
ING --> S3
ING --> AI
ING --> DDB
MATCH --> DDB
MATCH --> AI
MATCH --> EV
MATCH --> KMS : Sign
MATCH --> S3
@enduml
```
A browser reaches one HTTP API (template.yaml:322) served by a single Lambda router (backend/api/app.py), and uploads or downloads private objects through presigned S3 URLs. Scheduled pollers write the public notices table; an anonymous run of the ingest state machine fetches only CDSCO https PDFs (backend/common/safe_fetch.py). A household (identified by an X-Household header) registers items, the match state machine decides, waits for a human approval token, then writes a claim letter and seals evidence in an Object Lock bucket signed by a KMS key.

## Pillar Scorecard
| Pillar | Score (1-5) | Capabilities Assessed | Key Strength | Key Gap |
| -------- | ------------- | ------------------- | -------------- | --------- |
| Security | 3 | 11/11 | Managed serverless stack, no secrets, public-access blocks, KMS signing and Object Lock evidence, atomic approval gate | No access logs, alarms or detection for an anonymous public API; no user identity, WAF or incident plan |

Cloud Foundations is not in scope for this pillar-scoped review, so its row is omitted. The other five workload pillars were not requested.

## Per-Question Assessment
| ID | Capability | Status | Risk | Key Evidence |
| --- | --- | --- | --- | --- |
| SEC01 | Securely operate your workload | Partially Implemented | Medium | I 1, PI 3, NI 2, CD 1; worst SEC01-BP06 (no threat model); managed services reduce scope |
| SEC02 | Identity management | Partially Implemented | Medium | I 2, PI 1, NI 1, CD 1; worst SEC02-BP04 (no identity provider); no secrets, role credentials only |
| SEC03 | Permissions management | Partially Implemented | Medium | PI 3, NA 2; worst SEC03-BP01 (ApiFunction role broader than needed) |
| SEC04 | Detection | Partially Implemented | High | PI 1, NI 1; worst SEC04-BP01 (no access logs, retention or alarms) |
| SEC05 | Protecting networks | Partially Implemented | Medium | I 1, PI 2, NI 1; worst SEC05-BP03 (no WAF) and SEC05-BP02 (throttle on one route) |
| SEC06 | Protecting compute | Partially Implemented | Medium | I 1, PI 3, NI 1; worst SEC06-BP04 (no code signing, no hashes) |
| SEC07 | Data classification | Partially Implemented | Medium | PI 2, NI 1, CD 1; worst SEC07-BP01 (no classification) and SEC07-BP04 (no expiry) |
| SEC08 | Protecting data at rest | Partially Implemented | Medium | I 2, PI 2; worst SEC08-BP01 (signing key deleted with stack) and SEC08-BP03 (no PITR) |
| SEC09 | Protecting data in transit | Partially Implemented | Medium | I 1, PI 2; worst SEC09-BP02 (no TLS-only bucket policy) |
| SEC10 | Incident response | Partially Implemented | Medium | PI 1, NI 4; worst SEC10-BP02 (no incident plan) |
| SEC11 | Application security | Partially Implemented | Medium | PI 6, NI 1, CD 1; worst SEC11-BP05 (single author, no reviewer) and the CI scanning gaps |

## BP Ledger (compact: every in-scope BP)
Security (52 BPs, manifest order):

| BP ID | Status | Risk |
| --- | --- | --- |
| SEC01-BP01 | Partially Implemented | Low |
| SEC01-BP02 | Not Implemented | Low |
| SEC01-BP03 | Partially Implemented | Low |
| SEC01-BP04 | Implemented | - |
| SEC01-BP05 | Partially Implemented | Low |
| SEC01-BP06 | Not Implemented | Medium |
| SEC01-BP07 | Cannot Determine | - |
| SEC02-BP01 | Partially Implemented | Medium |
| SEC02-BP02 | Implemented | - |
| SEC02-BP03 | Implemented | - |
| SEC02-BP04 | Not Implemented | Medium |
| SEC02-BP05 | Cannot Determine | - |
| SEC03-BP01 | Partially Implemented | Medium |
| SEC03-BP02 | Partially Implemented | Medium |
| SEC03-BP03 | Partially Implemented | Low |
| SEC03-BP04 | Not Applicable | - |
| SEC03-BP05 | Not Applicable | - |
| SEC04-BP01 | Partially Implemented | High |
| SEC04-BP02 | Not Implemented | Medium |
| SEC05-BP01 | Implemented | - |
| SEC05-BP02 | Partially Implemented | Medium |
| SEC05-BP03 | Not Implemented | Medium |
| SEC05-BP04 | Partially Implemented | Low |
| SEC06-BP01 | Partially Implemented | Medium |
| SEC06-BP02 | Partially Implemented | Low |
| SEC06-BP03 | Implemented | - |
| SEC06-BP04 | Not Implemented | Medium |
| SEC06-BP05 | Partially Implemented | Low |
| SEC07-BP01 | Not Implemented | Medium |
| SEC07-BP02 | Partially Implemented | Low |
| SEC07-BP03 | Cannot Determine | - |
| SEC07-BP04 | Partially Implemented | Medium |
| SEC08-BP01 | Partially Implemented | Medium |
| SEC08-BP02 | Implemented | - |
| SEC08-BP03 | Partially Implemented | Medium |
| SEC08-BP04 | Implemented | - |
| SEC09-BP01 | Implemented | - |
| SEC09-BP02 | Partially Implemented | Medium |
| SEC09-BP03 | Partially Implemented | Low |
| SEC10-BP01 | Not Implemented | Low |
| SEC10-BP02 | Not Implemented | Medium |
| SEC10-BP03 | Not Implemented | Low |
| SEC10-BP04 | Not Implemented | Low |
| SEC10-BP05 | Partially Implemented | Low |
| SEC11-BP01 | Cannot Determine | - |
| SEC11-BP02 | Partially Implemented | Medium |
| SEC11-BP03 | Partially Implemented | Medium |
| SEC11-BP04 | Partially Implemented | Medium |
| SEC11-BP05 | Not Implemented | Medium |
| SEC11-BP06 | Partially Implemented | Medium |
| SEC11-BP07 | Partially Implemented | Medium |
| SEC11-BP08 | Partially Implemented | Medium |

Evidence ledger: `ledger/` (13 shard files, `spot-check.md`)

## Critical and High Risk Findings

### F-01 (High, Security) No access logs, retention, alarms or detection for the anonymous public API
- **Description**: The HTTP API has no access log settings, the three state machines have no logging, no log group sets retention, and the template defines no alarm, dashboard, SNS topic, GuardDuty, Config or CloudTrail resource. Abuse of the anonymous routes could not be reconstructed or noticed.
- **BP text** (SEC04-BP01 anti-pattern): "Organizations set no retention policy, so investigators lose historical data or storage costs grow without bound." (SEC04-BP02 outcome: "Metrics, alarms, and dashboards turn security data into signals your team can act on.")
- **Evidence**: template.yaml:322-338 (HttpApi, no AccessLogSettings), template.yaml:895-963 (state machines, no LoggingConfiguration), no AWS::Logs or alarm resource anywhere; backend/matcher/notify.py:217 and backend/matcher/decide.py:279 are the only application log calls on error paths.
- **Impact assessment**: Impact Moderate, Likelihood High.
- **Recommendation**: Add AccessLogSettings on HttpApi to an encrypted log group with RetentionInDays, enable state machine logging, set retention on function log groups, add alarms (API 5xx and throttles, Lambda errors, state machine failures, KMS ScheduleKeyDeletion and Sign volume) to an SNS topic, and enable GuardDuty.
- **Effort**: Low to medium (one to two days). **AWS services**: API Gateway, CloudWatch Logs and alarms, Step Functions, SNS, GuardDuty, CloudTrail.

## Medium Risk Findings
- **F-02 Users have no identity (Impact Moderate, Likelihood Low)**: a self-issued `hh_` id in a header is the only credential for items, cases and approvals (households.py:41-79, template.yaml:328; CLAUDE.md "No auth"). SEC02-BP04 anti-pattern: "Teams build a separate authentication system for each application." Also SEC02-BP01, SEC03-BP02, SEC09-BP03. Add Cognito with a JWT authorizer on household routes; keep the notice feed anonymous.
- **F-03 Public API edge (Impact Moderate, Likelihood Medium)**: no WAF resource exists and only POST /ingest/run is throttled (template.yaml:334-338), so anonymous Textract, Comprehend, upload and check routes are unmetered; presigned PUT does not enforce the declared 10 MB (ui_api.py:34). SEC05-BP03 outcome: "Inspect traffic between your network layers to confirm it matches expected patterns." Also SEC05-BP02. Add CloudFront with WAF, per-route throttles and reserved concurrency.
- **F-04 ApiFunction role is broader than its code (Impact Moderate, Likelihood Medium)**: the internet-facing function has CRUD on all three tables and three buckets and `states:*` on `Resource: "*"` (template.yaml:352-400) though it never writes notices or evidence. SEC03-BP01 anti-pattern: "Services deploy with broad permissions rather than function-specific access." Narrow to read-only and exact ARNs.
- **F-05 Dependency and supply-chain controls (Impact Moderate, Likelihood Medium)**: layer libraries install from public PyPI with ranges, no hashes, scan, SBOM, signing or Dependabot (backend/Makefile:23, ci.yml). SEC06-BP04 anti-pattern: "Internally built software, code, and libraries go unsigned, even when used only in the team's own deployments." Also SEC11-BP03, SEC11-BP06, SEC06-BP01, SEC06-BP02, SEC06-BP05, SEC01-BP03. Pin with hashes, add pip-audit, Inspector Lambda scanning and Dependabot.
- **F-06 No reviewer, manual deploys (Impact Moderate, Likelihood Medium)**: 124 commits by one author, no merges, deploy by `sam deploy` from a workstation profile with `confirm_changeset = false` (samconfig.toml:14). SEC11-BP05 outcome: "A reviewer other than the author approves every change before it merges or deploys." Also SEC11-BP07, SEC11-BP08. Use pull requests and an OIDC-role pipeline with SHA-pinned actions.
- **F-07 Raw exception text returned to callers (Impact Minor, Likelihood High)**: app.py:338 and about fifteen 502 paths return `Type: message` of boto and library errors (ingest_api.py:197,729; case_api.py:237,277,295). SEC11-BP02 outcome: "Your organization has a defined set of secure coding guidelines that teams apply consistently across projects and application types." Return a fixed body, log server-side.
- **F-08 Buckets accept plaintext requests (Impact Moderate, Likelihood Low)**: no bucket policy denies `aws:SecureTransport=false` on RawBucket, EvidenceBucket or ClaimsBucket (template.yaml:218-289). SEC09-BP02 outcome: "Encryption in transit protects data as it moves between systems and across networks you do not control." Add the deny policy.
- **F-09 Signing key and tables are deleted with the stack (Impact Moderate, Likelihood Low)**: SigningKey has DeletionPolicy Delete (template.yaml:296-297) while EvidenceBucket is Retain, so evidence signatures become unverifiable; tables have no PITR or backup (L115-213). SEC08-BP01 anti-pattern: "Teams schedule key deletion without a review process, and lose the data the key protected." Also SEC08-BP03. Retain the key, enable PITR, add AWS Backup.
- **F-10 No data classification or expiry (Impact Moderate, Likelihood Medium)**: nothing records which data is sensitive (medicine lists, strip photos, vehicle numbers) and uploads and household rows never expire (template.yaml:218-246, no TTL). SEC07-BP01 anti-pattern: "Teams operate without a formal data classification policy that defines sensitivity levels and their handling requirements." Also SEC07-BP02, SEC07-BP04. Write the inventory, add an uploads/ lifecycle rule and TTL.
- **F-11 No threat model, no regular penetration test (Impact Moderate, Likelihood Medium)**: only two author-written probes exist (scripts/ingest_url_probe.py, scripts/item_takeover_probe.py). SEC01-BP06 anti-pattern: "Teams rely on unstructured, one-off reviews to find threats in complex systems." Also SEC11-BP04. Write a STRIDE model and schedule an independent test.
- **F-12 No incident response preparation (Impact Moderate, Likelihood Medium)**: no plan, contacts, playbooks, exercise or review process exists; the alert address defaults to noreply@example.com (template.yaml:26). SEC10-BP02 outcome: "An incident management plan gives your team a known way to act when a security event occurs." Also SEC10-BP01, SEC10-BP03, SEC10-BP04, SEC10-BP05. Write a one-page plan with a kill switch (EnableSchedules, route removal) and two playbooks.

## Low Risk Findings
| ID | Pillar | Title | Recommendation |
| --- | --- | --- | --- |
| L-01 | Security | No policy-as-code gate or drift check on template.yaml (SEC05-BP04: "You define your network protections as templates held in a version control system."; SEC01-BP05) | Add cfn-guard rules to ci.yml and a scheduled stack drift check |
| L-02 | Security | No detective control for public or cross-account access (SEC03-BP03: "You know which of your resources are shared, whether publicly or cross-account, and with which principals.") | Enable IAM Access Analyzer and an S3 public-access Config rule or alarm |
| L-03 | Security | No written control objectives (SEC01-BP02: "Control objectives translate compliance obligations and identified risks into outcomes your controls must achieve.") | Pick a baseline such as AWS Foundational Security Best Practices and record it |
| L-04 | Security | One account, one environment (SEC01-BP01: "Development, staging, and production share one account, so a change in one environment affects the others.") | Add a second account for pre-production when the project grows |

## Cross-Pillar Trade-offs
- **Security vs cost (Cost Optimization)**: the edge layer in F-03 (CloudFront plus AWS WAF, SEC05-BP03 "Inspect traffic between your network layers to confirm it matches expected patterns."), GuardDuty and Inspector (F-05, SEC06-BP05) and PITR with AWS Backup (F-09, SEC08-BP03: "Manual data protection controls drift out of compliance as storage grows and changes.") add recurring charges. For a standard-criticality workload, start with the free or per-use controls (access logs with short retention, alarms, TLS policy, role narrowing) and add WAF with a rate-based rule when traffic appears.
- **Security vs delivery speed (Operational Excellence)**: a reviewer and pipeline gate (F-06, SEC11-BP05: "A reviewer other than the author approves every change before it merges or deploys.") slows a one-developer team. Resolve with pull requests that automated scanners and an automated reviewer approve, and keep human review for IAM, template and approval-gate changes.
- **Security vs usability and reliability**: signing households in (F-02, SEC02-BP04) adds friction for a demo-first product, and keeping the signing key and tables on stack deletion (F-09, SEC08-BP01) blocks the one-command teardown the template currently allows. Resolve by keeping the anonymous notice feed open, requiring sign-in only for household routes, and documenting a teardown that deliberately schedules key deletion after evidence is exported.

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
| **Do First** (High Importance, Low Effort) | Implement immediately | F-01, F-04, F-07, F-08, F-09 |
| **Plan** (High Importance, High Effort) | Schedule in roadmap, break into phases | F-02, F-03, F-05, F-06, F-11 |
| **Delegate** (Low Importance, Low Effort) | Batch together, assign to available team member | F-10, F-12, L-01, L-02 |
| **Defer** (Low Importance, High Effort) | Revisit in next iteration | L-03, L-04 |

### Solution Characteristics

For each solution in "Do First" and "Plan":
- **SMART goal**: Specific, Measurable, Achievable, Relevant, Time-bound (stated per row below)
- **Owner**: the sole developer, with the roles named below
- **Simple over complex**: configuration changes in template.yaml before new services
- **Two-way door decisions**: every change is a SAM resource or parameter that can be reverted by redeploying the previous template
- **Pattern-based**: reuse one logging module and one deny-non-TLS bucket policy for all three buckets

## Prioritized Remediation Plan

### Quick Wins (< 1 week) — "Do First" quadrant
| Finding | Action | SMART Goal | Owner Suggestion | Effort |
| --------- | -------- | ----------- | ----------------- | -------- |
| F-01 | HttpApi AccessLogSettings, log group retention, five alarms to SNS, GuardDuty on | By 2026-12-05, 100% of API requests logged with 30-day retention and 5 alarms firing a test notification | Developer (operations) | 1-2 days |
| F-04 | Narrow ApiFunction: read-only notices, GetObject on evidence/claims, exact state machine ARNs | By 2026-12-05, `states:*` and CRUD policies removed from ApiFunction and make validate-live passes | Developer (infrastructure) | 0.5 day |
| F-07 | Fixed error body, server-side logging of exceptions | By 2026-12-02, zero response bodies contain an exception class or message (tests added) | Developer (backend) | 0.5 day |
| F-08 | Deny `aws:SecureTransport=false` bucket policy on three buckets | By 2026-12-02, an HTTP request to each bucket returns AccessDenied | Developer (infrastructure) | 2 hours |
| F-09 | Retain policy on SigningKey, PITR on items and cases tables | By 2026-12-05, SigningKey Retain and PITR enabled on 2 tables | Developer (infrastructure) | 2 hours |

### Foundation (1-4 weeks) — "Plan" quadrant
| Finding | Action | Phases | Effort | Dependencies |
| --------- | -------- | -------- | -------- | -------------- |
| F-03 | CloudFront and WAF in front of the HTTP API, per-route throttles, reserved concurrency, signed upload policy | 1) route throttles and concurrency 2) CloudFront and WAF rate rule 3) upload size policy | 1-2 weeks | F-01 logs to tune rules |
| F-05 | Hash-pinned layer deps, pip-audit and npm audit in CI, Dependabot, Inspector Lambda scanning | 1) lock and audit 2) Dependabot 3) CodeSigningConfig | 1 week | None |
| F-06 | Pull requests with required checks, OIDC deploy role, SHA-pinned actions | 1) PR workflow 2) OIDC role 3) deploy job with change-set review | 1-2 weeks | F-05 checks |
| F-11 | STRIDE model in Threat Composer, then a scoped penetration test | 1) model 2) mitigations 3) test | 2 weeks | F-01 for detection coverage |

### Strategic (1-3 months) — "Plan" quadrant (complex)
| Finding | Action | Phases | Effort | Dependencies |
| --------- | -------- | -------- | -------- | -------------- |
| F-02 | Cognito sign-in with JWT authorizer for household routes, migrate household ids to user ids | 1) design and data model 2) Cognito and authorizer 3) migrate and retire the header scheme | 4-6 weeks | F-03 edge layer; keep demo household anonymous (two-way door) |

### Delegate (batch & assign) — "Delegate" quadrant
| Finding | Action | Owner Suggestion | Effort |
| --------- | -------- | ----------------- | -------- |
| F-10 | One-page data inventory, uploads/ lifecycle rule, TTL attribute | Developer or documentation helper | 1 day |
| F-12 | One-page incident plan, contacts, two playbooks, annual tabletop | Developer | 1 day |
| L-01 | cfn-guard rules and scheduled drift check | Developer | 0.5 day |
| L-02 | IAM Access Analyzer and S3 public-access alarm | Developer | 2 hours |

### Deferred — Revisit Next Iteration
- L-03 (written control objectives): a baseline standard adds little before logging and identity exist; revisit after F-01 and F-02.
- L-04 (separate non-production account): cost and effort exceed the risk while one developer owns one small workload; revisit when a second developer joins.

## Next Steps
1. Turn on API access logging, log retention and the five alarms (F-01) and enable GuardDuty.
2. Add the deny-non-TLS policy to the three buckets and set SigningKey to Retain with PITR on the tables (F-08, F-09).
3. Narrow the ApiFunction role to what the code uses (F-04).
4. Replace returned exception text with a fixed error body and add a test that fails if a response contains an exception class (F-07).
5. Start pull requests with required CI checks and add dependency auditing to ci.yml (F-06, F-05).

Would you like me to:

- Deep-dive into a specific pillar with expanded analysis?
- Generate IaC templates to remediate a specific finding?
- Create a migration plan for a specific architectural change?
- Compare your workload against a specific WA Lens in detail?
- Turn these findings into guardrails (Config rules, alarms, permissions boundaries, SCPs, cfn-guard or CDK checks) that I deploy after you confirm and then test?
- Produce a WA Tool import for tracking in the AWS console? (Best practice IDs in this report come from the live framework and may not match the WA Tool's built-in lens.)


