# Well-Architected Review: RecallIndia (Security pillar)

> **Published copy.** The skill marks its reports confidential because they describe gaps that are still open. This copy is the skill's output with local paths made relative; nothing else is changed. It is the second Security run, made on the fixed code (commit `1f2e7bc`) with the first run's reports removed from the working copy.

## Coverage Audit
- Review status: COMPLETE — 52 of 52 in-scope BPs read in full, self-checked and spot-checked
- Run: 20261127T212230Z-q7m2, started 2026-11-27T21:22:30Z — every count in this audit covers this run id only
- Review Integrity: no embedded instructions found
- Review mode: pillar-scoped (units: Security; 52 of 261 framework BPs)
- Cloud Foundations: not in scope (pillar-scoped review that did not name Cloud Foundations; no organization-level evidence in the repository either)
- BP pages read: 52 / 52 in scope
- Unreadable BP pages (page_unreadable): none (cap 3; user-accepted degraded run: no)
- Read proof (agent-checked, not machine-verified): 52 rows with end_index == total_length and truncated false copied from the tool response, and two verbatim quotes (opening and tail) · retrieval_method: mcp_read 52, web_fetch 0
- Read proof unverified: none
- Spot-check: 10 pages re-read (fixed sample: first BP of S01 and of 9 evenly spaced shards; no web_fetch or page_unreadable rows), 10 passed, 0 shards redone; it confirms the sampled quotes are on the page, not every row (agent-checked by the reviewing agent; the sample is fixed by the shard plan and known in advance)
- Corpus provenance: https://docs.aws.amazon.com/wellarchitected/latest/framework/toc-contents.json, retrieved 2026-11-27T21:24:00Z, retrieval_method mcp_toc_index, index length 34791; 7 units, 57 capabilities, 261 BPs in the live index; Security: 11 capabilities, 52 BPs. Inventories of the six out-of-scope units hold IDs and hrefs only (no titles) and were generated with one shell loop from the index IDs; the Security inventory is complete with titles.
- Status distribution (52 BPs): Implemented 6, Partially Implemented 28, Not Implemented 10, Not Applicable 2, Cannot Determine 6
- Evidence scope: code and IaC only (template.yaml, samconfig.toml, backend/, app/, scripts/, Makefile, .github/workflows/); no AWS account calls were made, so live settings (CloudTrail, GuardDuty, Access Analyzer, account contacts, key age of the deploy profile) are Cannot Determine or stated as not in the IaC.
- Evidence ledger: ledger/ — 13 shard files, 52 rows (one per in-scope BP: URL, retrieval_method, read proof, verbatim opening and tail quotes, status, evidence), spot-check.md

## Executive Summary
- **Date**: 2026-11-27
- **Workload**: RecallIndia
- **Business Criticality**: Standard
- **Lens Applied**: General
- **Packages Analyzed**: template.yaml, samconfig.toml, backend/ (Lambdas, Step Functions definitions), app/ (Next.js static export), scripts/, Makefile, .github/workflows/ci.yml
- **Capabilities Assessed**: 11/11 (Security)
- **Findings**: 0 Critical, 0 High, 11 Medium, 3 Low
- **Overall Maturity**: 3 — serverless design removes host-level risk and the approval gate, evidence signing and PDF URL allowlist are well built, but the public API has no authentication, edge protection, detection or supply-chain scanning (scored from the Security pillar only; no other workload pillar was in scope)

Strengths worth keeping: every Lambda has its own role built from SAM policy templates; no static AWS keys, no hardcoded secrets, and a pre-commit secret scan; all three buckets block public access and encrypt by default; the evidence bucket combines versioning, Object Lock and a KMS signature that the API can verify; approvals use an atomic conditional update before a Step Functions task token is spent, and the token is never returned; PDF fetching is limited to https CDSCO hosts with a size cap and PDF check; abuse caps limit households, items and approvals. The gaps are mostly missing guardrails around an intentionally anonymous demo API rather than broken controls.

## Architecture Overview
```plantuml
@startuml
title RecallIndia (ap-south-1)
actor "Household browser\n(X-Household id in localStorage)" as U
rectangle "Amplify Hosting\n(Next.js static export)" as AMP
rectangle "API Gateway HTTP API\n(no authorizer, no WAF,\nno access log)" as APIGW
rectangle "ApiFunction (Lambda)" as API
rectangle "Pollers x4 (Lambda)\nEventBridge Scheduler" as POLL
rectangle "Step Functions x3\nmatch / household / ingest\n(task-token approval)" as SFN
rectangle "Matcher + Ingest Lambdas" as ML
database "DynamoDB\nnotices / items / cases" as DDB
database "S3 raw / claims\n(SSE-S3, BPA)" as S3
database "S3 evidence\n(Object Lock GOVERNANCE 30d)" as EV
rectangle "KMS RSA_2048\nSIGN_VERIFY" as KMS
cloud "Textract / Comprehend\nSES / Bedrock(off)" as AI
cloud "CPSC / NHTSA / openFDA /\nCDSCO (external)" as EXT
U --> AMP : HTTPS
U --> APIGW : HTTPS, CORS AppOrigins
U --> S3 : presigned PUT/GET
APIGW --> API
API --> DDB
API --> S3
API --> EV
API --> SFN
API --> KMS : Verify
API --> AI
POLL --> EXT : HTTPS
POLL --> DDB
SFN --> ML
ML --> DDB
ML --> S3
ML --> EV
ML --> KMS : Sign
ML --> AI
ML --> EXT : CDSCO PDFs (allowlist)
@enduml
```
RecallIndia is entirely serverless in one account in ap-south-1. A static Next.js app on Amplify calls one HTTP API in front of a single API Lambda. Four scheduled pollers write regulator notices to DynamoDB; Step Functions run matching, household copies and PDF ingest, with a human approval step that holds a task token on the case. After approval a Lambda signs the evidence digest with KMS, writes it to the Object Lock bucket and renders the claim letter. Trust boundaries: the internet to the HTTP API (anonymous), the browser to S3 through short-lived presigned URLs, and Lambda egress to regulator hosts.

## Pillar Scorecard
| Pillar | Score (1-5) | Capabilities Assessed | Key Strength | Key Gap |
| -------- | ------------- | ------------------- | -------------- | --------- |
| Security | 3 | 11/11 | Managed services only, per-function roles, atomic approval gate, KMS-signed locked evidence, CDSCO-only fetch allowlist | Anonymous API with no edge protection, detection or dependency scanning; no threat model or incident plan |

## Per-Question Assessment
| ID | Capability | Status | Risk | Key Evidence |
| --- | --- | --- | --- | --- |
| SEC01 | Securely operate your workload | Partially Implemented | Medium | I1 PI4 NI1 NA0 CD1; worst SEC01-BP06 (no threat model), SEC01-BP03 |
| SEC02 | Identity management | Partially Implemented | Medium | I2 PI2 NI0 NA0 CD1; worst SEC02-BP01, SEC02-BP04 (no user identity provider) |
| SEC03 | Permissions management | Partially Implemented | Medium | I0 PI3 NI0 NA2 CD0; worst SEC03-BP01 (broad grants) |
| SEC04 | Detection | Partially Implemented | Medium | I0 PI1 NI1 NA0 CD0; worst SEC04-BP02 (no alarms) |
| SEC05 | Protecting networks | Partially Implemented | Medium | I1 PI2 NI1 NA0 CD0; worst SEC05-BP03 (no WAF), SEC05-BP02 |
| SEC06 | Protecting compute | Partially Implemented | Medium | I1 PI3 NI1 NA0 CD0; worst SEC06-BP01 (no vulnerability scanning), SEC06-BP04 |
| SEC07 | Data classification | Partially Implemented | Medium | I0 PI1 NI3 NA0 CD0; worst SEC07-BP01, SEC07-BP04 |
| SEC08 | Protecting data at rest | Partially Implemented | Medium | I0 PI4 NI0 NA0 CD0; worst SEC08-BP01, SEC08-BP03 |
| SEC09 | Protecting data in transit | Partially Implemented | Low | I1 PI2 NI0 NA0 CD0; worst SEC09-BP02, SEC09-BP03 |
| SEC10 | Incident response | Not Implemented | Medium | I0 PI0 NI2 NA0 CD3; worst SEC10-BP02, SEC10-BP03 |
| SEC11 | Application security | Partially Implemented | Medium | I0 PI6 NI1 NA0 CD1; worst SEC11-BP05, SEC11-BP03, SEC11-BP06 |

## BP Ledger (compact: every in-scope BP)
| BP ID | Status | Risk |
| --- | --- | --- |
| SEC01-BP01 | Partially Implemented | Low |
| SEC01-BP02 | Partially Implemented | Low |
| SEC01-BP03 | Partially Implemented | Medium |
| SEC01-BP04 | Implemented | - |
| SEC01-BP05 | Partially Implemented | Low |
| SEC01-BP06 | Not Implemented | Medium |
| SEC01-BP07 | Cannot Determine | - |
| SEC02-BP01 | Partially Implemented | Medium |
| SEC02-BP02 | Implemented | - |
| SEC02-BP03 | Implemented | - |
| SEC02-BP04 | Partially Implemented | Medium |
| SEC02-BP05 | Cannot Determine | - |
| SEC03-BP01 | Partially Implemented | Medium |
| SEC03-BP02 | Partially Implemented | Low |
| SEC03-BP03 | Partially Implemented | Low |
| SEC03-BP04 | Not Applicable | - |
| SEC03-BP05 | Not Applicable | - |
| SEC04-BP01 | Partially Implemented | Medium |
| SEC04-BP02 | Not Implemented | Medium |
| SEC05-BP01 | Implemented | - |
| SEC05-BP02 | Partially Implemented | Medium |
| SEC05-BP03 | Not Implemented | Medium |
| SEC05-BP04 | Partially Implemented | Low |
| SEC06-BP01 | Not Implemented | Medium |
| SEC06-BP02 | Partially Implemented | Low |
| SEC06-BP03 | Implemented | - |
| SEC06-BP04 | Partially Implemented | Medium |
| SEC06-BP05 | Partially Implemented | Low |
| SEC07-BP01 | Not Implemented | Medium |
| SEC07-BP02 | Partially Implemented | Low |
| SEC07-BP03 | Not Implemented | Low |
| SEC07-BP04 | Not Implemented | Medium |
| SEC08-BP01 | Partially Implemented | Medium |
| SEC08-BP02 | Partially Implemented | Low |
| SEC08-BP03 | Partially Implemented | Medium |
| SEC08-BP04 | Partially Implemented | Low |
| SEC09-BP01 | Implemented | - |
| SEC09-BP02 | Partially Implemented | Low |
| SEC09-BP03 | Partially Implemented | Low |
| SEC10-BP01 | Cannot Determine | - |
| SEC10-BP02 | Not Implemented | Medium |
| SEC10-BP03 | Not Implemented | Medium |
| SEC10-BP04 | Cannot Determine | - |
| SEC10-BP05 | Cannot Determine | - |
| SEC11-BP01 | Cannot Determine | - |
| SEC11-BP02 | Partially Implemented | Low |
| SEC11-BP03 | Partially Implemented | Medium |
| SEC11-BP04 | Partially Implemented | Medium |
| SEC11-BP05 | Not Implemented | Medium |
| SEC11-BP06 | Partially Implemented | Medium |
| SEC11-BP07 | Partially Implemented | Medium |
| SEC11-BP08 | Partially Implemented | Low |

Evidence ledger: `ledger/` (13 shard files and `spot-check.md`)

## Critical and High Risk Findings
None. No BP gap rated above Medium. The two items closest to High are F-01 (no authentication on routes that seal evidence and write claim letters) and F-09 (no scanning of libraries that parse anonymous uploads); both stay Medium because the household id has 40 bits of entropy and the abuse caps bound the damage.

## Medium Risk Findings
**F-01 (Security, Impact Moderate, Likelihood Medium): no user authentication; one household id guards approvals and claims** (SEC02-BP01, SEC02-BP04, with Low gaps SEC03-BP02, SEC09-BP03). HttpApi has no authorizer (template.yaml:322-337); the x-household header (backend/common/households.py:30-69) is the only credential for approve/reject and claim links. BP quote: "Teams rely on single-factor authentication for sensitive operations instead of matching authentication strength to risk." Fix: Cognito user pool plus JWT authorizer on household, item and case routes.

**F-02 (Impact Moderate, Likelihood Medium): only one anonymous route is throttled** (SEC05-BP02). Only POST /ingest/run has limits (template.yaml:334-337); /items/ocr (Textract), /items/normalise, /uploads, /households and /items/{id}/check run state machines or AWS APIs unlimited. BP quote: "You permit only the flows your components need to reach their clients, their dependencies, and each other." Fix: DefaultRouteSettings throttling plus per-route limits and a budget alarm.

**F-03 (Impact Moderate, Likelihood Medium): no WAF or request inspection; no policy-as-code on network protections** (SEC05-BP03, SEC05-BP04). No WAFv2 resource exists and an HTTP API cannot take a web ACL directly; cfn-lint is the only template check (ci.yml:41-42). BP quote: "Your allow and deny decisions rest on explicit rules, current threat intelligence, and deviation from baseline behavior." Fix: CloudFront with AWS WAF managed rules in front, and cfn-guard in CI.

**F-04 (Impact Moderate, Likelihood Medium): no access logs, state machine logs, retention or alarms** (SEC04-BP01, SEC04-BP02). No AccessLogSettings, LoggingConfiguration, LogGroup retention, alarm or dashboard in template.yaml. BP quote: "Organizations set no retention policy, so investigators lose historical data or storage costs grow without bound." Fix: encrypted access-log group, SFN logging, RetentionInDays, and alarms on 5xx, throttles, failed executions and KMS Sign.

**F-05 (Impact Moderate, Likelihood Medium): over-broad IAM on the API role** (SEC03-BP01). ApiFunction has S3Crud on the evidence bucket though it only reads it, and Textract, Comprehend, SES, Bedrock and states:Describe/List use Resource "*" (template.yaml:352-401, 694, 749, 797). BP quote: "Services deploy with broad permissions rather than function-specific access." Fix: S3ReadPolicy for evidence, scoped state machine ARNs and identity ARNs.

**F-06 (Impact Moderate, Likelihood Low): signing key is deleted with the stack while evidence is retained** (SEC08-BP01). SigningKey has DeletionPolicy and UpdateReplacePolicy Delete while the evidence bucket is Retain (template.yaml:251-254, 295-298), so retained signatures could no longer be verified. BP quote: "Teams schedule key deletion without a review process, and lose the data the key protected." Fix: set both policies to Retain and alarm on key deletion events.

**F-07 (Impact Moderate, Likelihood Low): no backups, deletion protection or drift detection on data stores** (SEC08-BP03). Tables lack point-in-time recovery and deletion protection and use DeletionPolicy Delete (template.yaml:114-213); no Config or cfn-guard check. BP quote: "Teams configure controls once and never monitor or audit them for drift." Fix: enable PITR and DeletionProtection on Items and Cases, add Config rules and CloudFormation drift checks.

**F-08 (Impact Moderate, Likelihood Medium): no data classification or expiry for personal data** (SEC07-BP01, SEC07-BP04, with Low gaps SEC07-BP02, SEC07-BP03). No document names data types or handling; no S3 lifecycle, no DynamoDB TTL, no delete of uploads/ photos. BP quote: "Teams retain data beyond its usefulness and its required retention period." Fix: one-page data inventory, 1-day lifecycle for uploads/, TTL on non-demo household rows.

**F-09 (Impact Moderate, Likelihood Medium): no vulnerability, dependency or integrity controls on the supply chain** (SEC11-BP03, SEC11-BP06, SEC06-BP01, SEC06-BP04, SEC01-BP03; Low: SEC06-BP02, SEC06-BP05). CI runs lint and tests only; Python ranges install from public PyPI unhashed (backend/Makefile:19-21); Lambda code is unsigned; Pillow and pdfplumber parse anonymous input. BP quote: "Developers pull dependencies straight from public repositories, tying their ability to build to the availability and integrity of those repositories." Fix: pip-audit/npm audit, Dependabot, Inspector, hashed installs, code signing.

**F-10 (Impact Moderate, Likelihood Medium): manual deploys from a workstation into the only account; no second reviewer** (SEC11-BP05, SEC11-BP07; Low: SEC11-BP08, SEC01-BP01, SEC01-BP05). sam deploy runs with confirm_changeset=false from a profile (samconfig.toml:13; Makefile:61-68); one developer writes AI-assisted code and approves it. BP quote: "The same person writes and approves the change." Fix: pull requests with an automated security reviewer, a deploy pipeline via GitHub OIDC with changeset review, and a staging stack.

**F-11 (Impact Moderate, Likelihood Medium): no threat model, penetration test, incident plan or playbooks** (SEC01-BP06, SEC11-BP04, SEC10-BP02, SEC10-BP03). A repository search finds none of these; only a hostile-URL probe and approval adversarial tests exist. BP quote: "You maintain a current register of potential threats to your workload and their mitigations." Fix: a Threat Composer model of header tenancy, presigned URLs and cost abuse, a one-page incident plan, and a periodic API penetration test.

## Low Risk Findings
| ID | Pillar | Title | Recommendation |
| --- | --- | --- | --- |
| F-12 (SEC11-BP02) | Security | 500/502 bodies return exception text to anonymous callers (app.py:338, ingest_api.py:197); no written secure coding standard or security lint rules | Return generic errors and log detail; adopt OWASP ASVS and enable ruff S rules |
| F-13 (SEC09-BP02, SEC08-BP02, SEC08-BP04) | Security | No aws:SecureTransport deny on the three buckets; one default key class for all data; public PDFs and household photos share the Raw bucket | Add TLS-only bucket policies, move household data to a customer managed key, split uploads into their own bucket |
| F-14 (SEC01-BP02, SEC03-BP03, SEC07-BP03) | Security | No Access Analyzer, Security Hub or Macie control set; only evidence integrity has a stated objective | Enable Access Analyzer and Security Hub FSBP, write four control objectives |

## Cross-Pillar Trade-offs
- Security vs cost (SEC05-BP03 "You inspect and authorize traffic that crosses between your network layers", SEC04-BP01 logging): CloudFront, WAF and encrypted access logs add a monthly floor that a pay-per-request demo does not carry today; start with API throttling, log retention and a budget alarm, then add WAF when traffic justifies it.
- Security vs reliability and data lifecycle (SEC08-BP01, SEC08-BP03, SEC07-BP04): retaining the signing key and enabling PITR cost money and block the clean teardown the stack comment prefers; expiring uploads and household rows lowers cost and exposure, so use TTL for personal data and Retain only for the key and evidence.
- Security vs delivery speed (SEC11-BP05, SEC11-BP07): a pull-request gate and pipeline slow a one-person hackathon cadence; an automated security reviewer plus a changeset-reviewed pipeline gives most of the assurance without a second human.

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
| **Do First** (High Importance, Low Effort) | Implement immediately | F-02, F-04, F-05, F-06, F-07, F-08, F-09 |
| **Plan** (High Importance, High Effort) | Schedule in roadmap, break into phases | F-01, F-03, F-10, F-11 |
| **Delegate** (Low Importance, Low Effort) | Batch together, assign to available team member | F-12, F-13, F-14 |
| **Defer** (Low Importance, High Effort) | Revisit in next iteration | none |

### Solution Characteristics

For each solution in "Do First" and "Plan":
- **SMART goal**: Specific, Measurable, Achievable, Relevant, Time-bound
- **Owner**: the single developer (all roles); an AWS-experienced reviewer for the Plan items if one is available
- **Simple over complex**: template properties and CI steps before new services; Cognito and CloudFront only when the throttling and logging basics are in
- **Two-way door decisions**: authorizer, WAF and pipeline are added in front of or around the current design without changing routes or data
- **Pattern-based**: reuse AWS reference patterns (API Gateway access logging, DynamoDB PITR, Deployment Pipeline Reference Architecture, Threat Composer)

## Prioritized Remediation Plan

### Quick Wins (< 1 week) — "Do First" quadrant
| Finding | Action | SMART Goal | Owner Suggestion | Effort |
| --------- | -------- | ----------- | ----------------- | -------- |
| F-02 | DefaultRouteSettings throttling plus per-route limits on /items/ocr, /items/normalise, /uploads, /households, /items/{id}/check; budget alarm | Every cost-bearing anonymous route has a throttle in template.yaml and a monthly budget alert, deployed within 3 days | Developer | 0.5 day |
| F-04 | HttpApi AccessLogSettings, state machine LoggingConfiguration, LogGroups with RetentionInDays; alarms on API 5xx, throttles, ExecutionsFailed, Lambda Errors, KMS Sign volume to an encrypted SNS topic | Access and execution logs retained 90 days and 5 alarms active within 5 days | Developer | 1 day |
| F-05 | Replace ApiFunction S3Crud on the evidence bucket with S3ReadPolicy; scope states:Describe/List and SES/Textract/Bedrock grants | IAM Access Analyzer unused-access and policy review shows no wildcard Resource other than actions that require it, within 5 days | Developer | 0.5 day |
| F-06 | SigningKey and its alias DeletionPolicy/UpdateReplacePolicy Retain; alarm on ScheduleKeyDeletion | Key survives a test stack update and a deletion alarm exists, within 2 days | Developer | 1 hour |
| F-07 | PITR and DeletionProtection on Items and Cases (and Notices); add cfn-guard job | PITR on 3 tables and one cfn-guard rule set in CI within 5 days | Developer | 0.5 day |
| F-08 | S3 lifecycle (uploads/ expire after 1 day), DynamoDB TTL on non-demo household rows, one-page data inventory | Uploads older than 1 day absent and the inventory committed within 7 days | Developer | 1 day |
| F-09 | pip-audit and npm audit in ci.yml, Dependabot for pip and npm, hashed Python installs, Inspector Lambda scanning | CI fails on high-severity advisories and Dependabot is active within 7 days | Developer | 1 day |

### Foundation (1-4 weeks) — "Plan" quadrant
| Finding | Action | Phases | Effort | Dependencies |
| --------- | -------- | -------- | -------- | -------------- |
| F-01 | Cognito user pool, JWT authorizer on household, item, case and approval routes; keep notices public | 1) design identity use cases and session rules 2) add authorizer behind a feature flag 3) migrate households to user ids | 1-2 weeks | Decision to retire the header-only demo flow; F-02 throttles first |
| F-10 | Pull requests with an automated security reviewer; GitHub OIDC deploy role and pipeline with changeset review; Lambda code signing | 1) required checks on main 2) pipeline deploy 3) signing | 1-2 weeks | F-09 scanners in CI |
| F-11 | Threat Composer model, one-page incident plan, three playbooks (API abuse, household id leak, signing key misuse), annual penetration test | 1) model 2) plan and playbooks 3) test run and fixes | 2 weeks | F-04 alarms supply the triggers |

### Strategic (1-3 months) — "Plan" quadrant (complex)
| Finding | Action | Phases | Effort | Dependencies |
| --------- | -------- | -------- | -------- | -------------- |
| F-03 | CloudFront in front of the HTTP API with AWS WAF managed rules and a rate-based rule; policy-as-code checks on network protections | 1) CloudFront origin and custom header 2) WAF in count mode 3) enforce | 3-4 weeks | F-02 and F-04 baselines to tune rules; two-way door: CloudFront can be removed |
| F-10 (account separation) | Move production to a dedicated account with a staging stack | 1) staging stack 2) new account 3) cut over | 4-6 weeks | AWS Organizations or Control Tower |

### Delegate (batch & assign) — "Delegate" quadrant
| Finding | Action | Owner Suggestion | Effort |
| --------- | -------- | ----------------- | -------- |
| F-12 | Generic error bodies, log detail; ruff S rules; one-page coding standard | Developer or AI-assisted batch | 0.5 day |
| F-13 | aws:SecureTransport deny on three buckets; split uploads bucket; customer managed key for household data | Developer or AI-assisted batch | 1 day |
| F-14 | Enable Access Analyzer and Security Hub FSBP; write four control objectives | Developer or AI-assisted batch | 0.5 day |

### Deferred — Revisit Next Iteration
None. Account separation (part of F-10) is the heaviest item and sits in the Strategic table; revisit it if the service moves beyond a demo.

## Next Steps
1. Add throttling to every cost-bearing anonymous route and a budget alarm (F-02).
2. Turn on API access logs, state machine logs, log retention and five alarms (F-04).
3. Set the signing key to Retain and enable PITR and deletion protection on the tables (F-06, F-07).
4. Add pip-audit, npm audit and Dependabot to CI (F-09).
5. Narrow the API role's evidence-bucket and `*` grants (F-05), then schedule the Cognito authorizer design (F-01).

Would you like me to:

- Deep-dive into a specific pillar with expanded analysis?
- Generate IaC templates to remediate a specific finding?
- Create a migration plan for a specific architectural change?
- Compare your workload against a specific WA Lens in detail?
- Turn these findings into guardrails (Config rules, alarms, permissions boundaries, SCPs, cfn-guard or CDK checks) that I deploy after you confirm and then test?
- Produce a WA Tool import for tracking in the AWS console? (Best practice IDs in this report come from the live framework and may not match the WA Tool's built-in lens.)

