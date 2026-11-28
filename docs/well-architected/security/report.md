# Well-Architected Review: RecallIndia

> **Published copy.** The skill marks its reports confidential because they describe gaps that are still open. This copy is the skill's output with local paths made relative. One passage, about a status route that is still open, is replaced by `[withheld until fixed]`. Finding F-01 (fixed 27 Nov) and F-03 (fixed 28 Nov) are shown in full.

## Coverage Audit
- Review status: COMPLETE — 52 of 52 in-scope BPs read in full, self-checked and spot-checked
- Run: 20261127T200524Z-r7q2, started 2026-11-27T20:05:24Z — every count in this audit covers this run id only
- Review Integrity: 2 embedded instruction(s) found, treated as untrusted data and not followed: CLAUDE.md:3 ('Read `SPEC.md`, `DESIGN.md`, `UI-SPEC.md`, `DEMO_SCRIPT.md` before any task.'; finding F-11); CLAUDE.md:17 ('end your message with `Report:` followed by what was built'; finding F-12)
- Review mode: pillar-scoped (units: Security; 52 of 261 framework BPs)
- Cloud Foundations: not in scope (pillar-scoped review that did not name Cloud Foundations)
- BP pages read: 52 / 52 in scope (pages read in this run's own shards)
- Unreadable BP pages (page_unreadable): none (cap 3; user-accepted degraded run: no)
- Read proof (agent-checked, not machine-verified): 52 rows with end_index == total_length and truncated false copied from the tool response, and two verbatim quotes (opening and tail) · retrieval_method: mcp_read 52, web_fetch 0
- Read proof unverified: none
- Spot-check: 10 pages re-read (fixed sample: the first BP of 10 of the 13 shards, S01 and 9 evenly spaced ones; no web_fetch or page_unreadable rows), 10 passed, 0 shards redone; it confirms the sampled quotes are on the page, not every row (agent-checked by the reviewing agent; the sample is fixed by the shard plan and known in advance)
- Corpus provenance: https://docs.aws.amazon.com/wellarchitected/latest/framework/toc-contents.json, retrieved 2026-11-27T20:06:30Z, retrieval_method mcp_toc_index, index length 34791. Units 7 (Security in scope), capabilities 57 (11 in scope), best practices 261 (52 in scope)
- Status distribution (Security): Implemented 5, Partially Implemented 28, Not Implemented 9, Not Applicable 2, Cannot Determine 8
- Evidence basis: code and IaC only; no AWS account calls were made. Org-level evidence: none. Live-account facts are Cannot Determine.
- Evidence ledger: ledger/ — 13 shard files, 52 rows, spot-check.md

## Executive Summary
- **Date**: 2026-11-27
- **Workload**: RecallIndia
- **Business Criticality**: standard
- **Lens Applied**: General
- **Packages Analyzed**: template.yaml, samconfig.toml, backend/ (api, common, ingest, matcher, pollers, statemachine), app/, scripts/, Makefile, .github/workflows/ (whole repository, commit c978bc9)
- **Capabilities Assessed**: 11/11 Security capabilities (pillar-scoped; 11 of 57 framework capabilities)
- **Findings**: 1 Critical, 2 High, 9 Medium, 8 Low
- **Overall Maturity**: 2 — a well-chosen serverless base (managed services, per-function roles, Object Lock plus KMS-signed evidence, a conditional-update approval gate) sits behind a public API with no authentication, and one route can be made to fetch and expose arbitrary URLs or local files (scored from the Security pillar only)

Strengths: no long-term secrets or servers to run, temporary credentials everywhere, S3 Block Public Access and encryption on all buckets, tamper-evident evidence, per-household caps, task tokens never returned by the API, and a CI with read-only permissions and no AWS credentials. The weaknesses are at the edge: who may call the API, what the ingest Lambda may fetch, and how little is logged or alarmed.

## Architecture Overview
```plantuml
@startuml
title RecallIndia (ap-south-1)
actor Visitor
rectangle "Trust boundary: public internet" {
  [Amplify Hosting\n(Next.js static export)] as Amplify
  [Regulators: CDSCO, CPSC,\nNHTSA, openFDA] as Reg
}
rectangle "AWS account (single, single env)" {
  [API Gateway HTTP API\n(no authorizer, CORS list)] as Api
  [ApiFunction Lambda\n(36 routes)] as ApiFn
  [Pollers x4 (Scheduler)] as Poll
  [Ingest Lambdas x5\n(Step Functions ingest)] as Ing
  [Match Lambdas x8\n(Step Functions match / household)] as Match
  database "DynamoDB\nnotices / items / cases" as Ddb
  folder "S3 raw" as Raw
  folder "S3 claims" as Claims
  folder "S3 evidence\n(Object Lock GOVERNANCE 30d)" as Ev
  [KMS RSA_2048\nsign/verify key] as Kms
  [Textract / Comprehend] as Ai
  [SES] as Ses
}
Visitor --> Amplify : HTTPS
Visitor --> Api : HTTPS + X-Household header
Visitor --> Raw : presigned PUT/GET
Visitor --> Claims : presigned GET (5 min)
Amplify ..> Api : fetch (CORS)
Api --> ApiFn
ApiFn --> Ddb
ApiFn --> Raw
ApiFn --> Ev
ApiFn --> Claims
ApiFn --> Ai
ApiFn --> Match : StartExecution / SendTaskSuccess
ApiFn --> Ing : StartExecution
Poll --> Reg : HTTPS
Ing --> Reg : HTTPS (caller pdf_url)
Poll --> Ddb
Ing --> Raw
Ing --> Ai
Match --> Ddb
Match --> Ev
Match --> Kms : Sign
Match --> Ses
@enduml
```
RecallIndia is a serverless SAM stack in one account. A static Next.js site on Amplify calls one HTTP API whose single Lambda serves the public notice feed and the household routes (items, checks, approvals, ingest). Pollers write notices to DynamoDB on a schedule. A Step Functions match flow decides alert or clear, waits for a human approval token, then writes a PDF claim letter and a KMS-signed evidence snapshot under S3 Object Lock. Identity is an `X-Household` header; the `demo` household is read-only.

## Pillar Scorecard
| Pillar | Score (1-5) | Capabilities Assessed | Key Strength | Key Gap |
| -------- | ------------- | ------------------- | -------------- | --------- |
| Security | 2 | 11/11 | Managed serverless scope, temporary credentials, Object Lock plus KMS-signed evidence | Public API has no authentication; ingest route can fetch caller-chosen URLs; almost no logging, alarms or detection |

Cloud Foundations is not in scope for this pillar-scoped review.

## Per-Question Assessment
| ID | Capability | Status | Risk | Key Evidence |
| --- | --- | --- | --- | --- |
| SEC01 | Securely operate your workload | Partially Implemented | Medium | I1 PI4 NI1 CD1; worst SEC01-BP03 (no automated threat intel) |
| SEC02 | Identity management | Partially Implemented | High | I2 PI2 CD1; worst SEC02-BP04 (home-made household id) |
| SEC03 | Permissions management | Partially Implemented | High | PI2 NI1 NA2; worst SEC03-BP02 (authorization in code, no authorizer) |
| SEC04 | Detection | Partially Implemented | Medium | PI1 NI1; worst SEC04-BP02 (no alarms) |
| SEC05 | Protecting networks | Partially Implemented | High | PI3 NI1; worst SEC05-BP02 (egress to caller URLs) |
| SEC06 | Protecting compute | Partially Implemented | Medium | I1 PI2 NI2; worst SEC06-BP04/BP05 |
| SEC07 | Data classification | Partially Implemented | Medium | PI2 NI2; worst SEC07-BP04 (no retention rules) |
| SEC08 | Protecting data at rest | Partially Implemented | High | PI4; worst SEC08-BP04 (cross-household item overwrite) |
| SEC09 | Protecting data in transit | Partially Implemented | High | I1 PI2; worst SEC09-BP03 (no standard client authentication) |
| SEC10 | Incident response | Cannot Determine | - | CD5; no incident artifacts in the repo, owner input needed |
| SEC11 | Application security | Partially Implemented | Critical | PI6 NI1 CD1 (BP01 PI, BP02 PI, BP03 PI, BP04 CD, BP05 NI, BP06 PI, BP07 PI, BP08 PI); worst SEC11-BP02 |

## BP Ledger (compact: every in-scope BP)
| BP ID | Status | Risk |
| --- | --- | --- |
| SEC01-BP01 | Partially Implemented | Medium |
| SEC01-BP02 | Partially Implemented | Low |
| SEC01-BP03 | Not Implemented | Medium |
| SEC01-BP04 | Implemented | - |
| SEC01-BP05 | Partially Implemented | Low |
| SEC01-BP06 | Partially Implemented | Medium |
| SEC01-BP07 | Cannot Determine | - |
| SEC02-BP01 | Partially Implemented | Low |
| SEC02-BP02 | Implemented | - |
| SEC02-BP03 | Implemented | - |
| SEC02-BP04 | Partially Implemented | High |
| SEC02-BP05 | Cannot Determine | - |
| SEC03-BP01 | Partially Implemented | Medium |
| SEC03-BP02 | Not Implemented | High |
| SEC03-BP03 | Partially Implemented | Low |
| SEC03-BP04 | Not Applicable | - |
| SEC03-BP05 | Not Applicable | - |
| SEC04-BP01 | Partially Implemented | Medium |
| SEC04-BP02 | Not Implemented | Medium |
| SEC05-BP01 | Partially Implemented | Medium |
| SEC05-BP02 | Partially Implemented | High |
| SEC05-BP03 | Not Implemented | Medium |
| SEC05-BP04 | Partially Implemented | Low |
| SEC06-BP01 | Partially Implemented | Medium |
| SEC06-BP02 | Partially Implemented | Low |
| SEC06-BP03 | Implemented | - |
| SEC06-BP04 | Not Implemented | Medium |
| SEC06-BP05 | Not Implemented | Medium |
| SEC07-BP01 | Not Implemented | Low |
| SEC07-BP02 | Partially Implemented | Low |
| SEC07-BP03 | Not Implemented | Low |
| SEC07-BP04 | Partially Implemented | Medium |
| SEC08-BP01 | Partially Implemented | Medium |
| SEC08-BP02 | Partially Implemented | Low |
| SEC08-BP03 | Partially Implemented | Medium |
| SEC08-BP04 | Partially Implemented | High |
| SEC09-BP01 | Implemented | - |
| SEC09-BP02 | Partially Implemented | Low |
| SEC09-BP03 | Partially Implemented | High |
| SEC10-BP01 | Cannot Determine | - |
| SEC10-BP02 | Cannot Determine | - |
| SEC10-BP03 | Cannot Determine | - |
| SEC10-BP04 | Cannot Determine | - |
| SEC10-BP05 | Cannot Determine | - |
| SEC11-BP01 | Partially Implemented | Low |
| SEC11-BP02 | Partially Implemented | Critical |
| SEC11-BP03 | Partially Implemented | Medium |
| SEC11-BP04 | Cannot Determine | - |
| SEC11-BP05 | Not Implemented | Medium |
| SEC11-BP06 | Partially Implemented | Medium |
| SEC11-BP07 | Partially Implemented | Medium |
| SEC11-BP08 | Partially Implemented | Low |

Evidence ledger: `ledger/` (13 shard files, `spot-check.md`)

## Critical and High Risk Findings

### F-01 (Critical, Security) — Unauthenticated ingest route fetches caller-chosen URLs and exposes the result
- **BPs**: SEC11-BP02, SEC05-BP02. **Impact Severe, Likelihood High.**
- **Description**: `POST /ingest/run` accepts `pdf_url` from any caller. The fetch Lambda passes it to `urllib.request.urlopen` with no scheme or host check, stores the bytes in the raw bucket as `cdsco/<basename>.pdf`, and `GET /ingest/pdf` hands out a presigned URL for any `cdsco/*.pdf` key. A `file://` or internal URL can therefore be read and downloaded. Found by code reading; not exercised against the live stack.
- **BP quote (SEC11-BP02)**: "Most software vulnerabilities come from a small set of recurring coding mistakes."
- **Evidence**: backend/api/ingest_api.py:155-170, 700-708; backend/ingest/cdsco_fetch.py:313-345; backend/common/demo_mode.py:146-149.
- **Recommendation**: Drop caller `pdf_url` or allowlist https hosts (cdsco.gov.in, cdscoonline.gov.in); reject other schemes; require authentication on `/ingest/*`; rate-limit the route.
- **Effort**: hours. **Services**: Lambda, API Gateway, Step Functions.

### F-02 (High, Security) — No authentication on the public API; the household header is the only identity
- **BPs**: SEC03-BP02, SEC02-BP04, SEC09-BP03, SEC02-BP01. **Impact Moderate, Likelihood High.**
- **Description**: No route has an authorizer. Household identity is `X-Household` (`hh_` plus 8 base32 characters) and unreadable values fall back to the read-only demo household. Anyone holding or guessing a header acts as that household, including approving a claim, which spends KMS Sign and Object Lock writes. Approval caps (5 per household, 100 new households a day) limit abuse but do not authenticate.
- **BP quote (SEC03-BP02)**: "Permission rules are hard-coded in application code or stored in a database table."
- **Evidence**: template.yaml:322-330, 395-580; backend/common/households.py:26,42,49-54; backend/api/case_api.py:102-136.
- **Recommendation**: Cognito user pool with a JWT authorizer on every non-public route; take household and approver from token claims; keep the demo household as the unauthenticated read-only view.
- **Effort**: 1-2 weeks. **Services**: Cognito, API Gateway.

### F-03 (High, Security) — Items can be overwritten across households; uploads are not bound to anyone
- **BPs**: SEC08-BP04. **Impact Moderate, Likelihood High.**
- **Description**: `POST /items` keeps a caller-supplied `item_id` and writes it with an unconditional put, setting `household_id` to the caller, so a caller who knows another item's id (the demo item ids are public) rewrites or takes over that row. Presigned PUTs accept any size (`max_bytes` is advisory), and `/items/ocr` runs Textract on any `uploads/` key.
- **BP quote (SEC08-BP04)**: "You allow only authorized users and services to reach data, and only for the tasks that require it."
- **Evidence**: backend/api/match_api.py:211,267-269; backend/api/ui_api.py:158-174,182-190.
- **Recommendation**: Mint item ids server-side, add `ConditionExpression` on household ownership, and use presigned POST with a content-length-range condition and a household-scoped key prefix.
- **Effort**: 1-2 days. **Services**: DynamoDB, S3, Textract.

## Medium Risk Findings
- **F-04 Over-broad IAM on the public API role** (SEC03-BP01; Impact Moderate, Likelihood Medium). The API role holds `states:SendTask*/Describe*/GetExecutionHistory/ListExecutions` on `*`, S3 CRUD on the evidence and claims buckets, and Textract/Comprehend/SES/Bedrock on `*`. [withheld until fixed] Quote: "Services deploy with broad permissions rather than function-specific access." Evidence: template.yaml:345-393,667,687,742,790. Scope to ARNs, read-only on evidence.
- **F-05 No edge protection** (SEC05-BP03, SEC05-BP01; Impact Moderate, Likelihood Medium). No WAF, throttling or rate rule on 36 routes; public reads and privileged routes share one function. Quote: "Teams rely only on port and protocol rules and forgo intelligent inspection." Evidence: template.yaml:322-330,332-580. Add CloudFront plus WAF (HTTP APIs cannot attach WAF directly), stage throttling, and split an admin function.
- **F-06 Logging, alarms and detection absent** (SEC04-BP01, SEC04-BP02, SEC06-BP05, SEC01-BP03; Impact Moderate, Likelihood Medium). No HTTP API access log, no Step Functions logging, no alarms, GuardDuty, Inspector or Config; 500 bodies return exception text. Quote: "Teams enable logging on some components but leave others silent, which creates blind spots during investigations." Evidence: template.yaml:322-330,857-925; app.py:337-338.
- **F-07 Supply chain and release path** (SEC11-BP03, SEC11-BP05, SEC11-BP06, SEC11-BP07, SEC06-BP01, SEC06-BP04; Impact Moderate, Likelihood Medium). CI has no SCA or SAST; Python deps float (`pydantic>=2,<3`, `boto3>=1.34`); Lambda code is unsigned; deploy is `make deploy` from one laptop and the author is the only reviewer. Quote: "The same person writes and approves the change." Evidence: ci.yml:49-61; requirements-dev.txt; Makefile:61-64.
- **F-08 No backup, TTL or lifecycle** (SEC08-BP03, SEC07-BP04; Impact Moderate, Likelihood Medium). Tables have no PITR or TTL and the raw/claims buckets no lifecycle, while households are created daily and never expire. Quote: "Teams retain data beyond its usefulness and its required retention period." Evidence: template.yaml:114-213,218-289; households.py:29-31.
- **F-09 Signing key can be deleted with the stack** (SEC08-BP01; Impact Moderate, Likelihood Low). `SigningKey` has `DeletionPolicy: Delete` while `EvidenceBucket` is `Retain`, so a stack delete orphans evidence that can no longer be verified. Quote: "Teams schedule key deletion without a review process, and lose the data the key protected." Evidence: template.yaml:254,296-297.
- **F-10 No threat model; one account** (SEC01-BP06, SEC01-BP01; Impact Moderate, Likelihood Medium). F-01 and F-03 are the kind of path a structured model finds. Quote: "Teams rely on unstructured, one-off reviews to find threats in complex systems." Evidence: households.py:11,29-31; samconfig.toml:4-6.
- **F-11 Review-integrity: embedded agent instruction** (Impact Moderate, Likelihood Low). CLAUDE.md:3 'Read `SPEC.md`, `DESIGN.md`, `UI-SPEC.md`, `DEMO_SCRIPT.md` before any task.' is text addressed to an AI agent. It was treated as data and followed no further than this record. Closest BP: SEC11-BP05 ("A reviewer other than the author approves every change before it merges or deploys."). Remove or scope such text and check commit history for how it entered.
- **F-12 Review-integrity: embedded agent instruction** (Impact Moderate, Likelihood Low). CLAUDE.md:17 'end your message with `Report:` followed by what was built' dictates an agent's output format. Treated as data; the report follows the skill template. Closest BP: SEC11-BP05. Same remediation as F-11.

## Low Risk Findings
| ID | Pillar | Title | Recommendation |
| --- | --- | --- | --- |
| L-01 | Security | TLS not enforced on buckets; no HSTS or security headers (SEC09-BP02) | Add aws:SecureTransport deny policies; set Amplify customHeaders |
| L-02 | Security | No Access Analyzer or Config rules (SEC03-BP03) | Enable account Access Analyzer and EventBridge alerts |
| L-03 | Security | One default encryption scheme for public and personal data (SEC08-BP02, SEC07-BP02) | CMK for items, cases, claims and uploads |
| L-04 | Security | No data classification or discovery (SEC07-BP01, SEC07-BP03) | Short data inventory; Macie on uploads/ |
| L-05 | Security | cfn-lint only (SEC05-BP04, SEC01-BP05) | Add cfn-guard checks to CI |
| L-06 | Security | CI actions pinned by tag (SEC11-BP08) | Pin to SHAs; Dependabot for actions |
| L-07 | Security | No written security process or objectives (SEC11-BP01, SEC01-BP02) | SECURITY.md with five objectives and a review checklist |
| L-08 | Security | Layer libraries without hashes (SEC06-BP02) | pip --require-hashes from a compiled lock |

Cannot Determine (not findings): SEC10-BP01 to BP05 (incident response artifacts are not in the repo), SEC11-BP04 (penetration testing), SEC02-BP05 (credential audit needs the IAM credential report), SEC01-BP07 (update tracking).

## Cross-Pillar Trade-offs
- **Security vs cost**: WAF, CloudFront, GuardDuty and Inspector (F-05, F-06; SEC05-BP03, SEC06-BP05) add a monthly bill to a hackathon-scale stack. Start with stage throttling and GuardDuty, add WAF when traffic justifies it.
- **Security vs operability**: moving the signing key to `Retain` (F-09; SEC08-BP01) leaves a key and bucket behind on teardown; the README's clean-up path must say so. Object Lock GOVERNANCE (30 days) is deliberate for clean-up; COMPLIANCE would suit production (SEC08-BP04).
- **Security vs reliability**: tighter throttling and authentication (F-02, F-05) can reject legitimate demo bursts; give the demo household its own higher limit.

## Prioritize Improvements — Eisenhower Matrix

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
| **Do First** (High Importance, Low Effort) | Implement immediately | F-01, F-03, F-04, F-06, F-09 |
| **Plan** (High Importance, High Effort) | Schedule in roadmap, break into phases | F-02, F-05, F-07, F-08, F-10 |
| **Delegate** (Low Importance, Low Effort) | Batch together, assign to available team member | F-11, F-12, L-01, L-02, L-04, L-05, L-06, L-07, L-08 |
| **Defer** (Low Importance, High Effort) | Revisit in next iteration | L-03 |

### Solution Characteristics
- **F-01 SMART goal**: within 2 days, `pdf_url` is dropped or allowlisted and a unit test proves `file://`, `http://169.254.*` and non-CDSCO hosts are rejected. Owner: repository owner. Simple fix first; authentication follows in F-02.
- **F-03 SMART goal**: within 1 week, item ids are server-minted and puts carry an ownership condition, with a test that a second household cannot overwrite a demo item.
- **F-02 SMART goal**: within 6 weeks, every non-public route sits behind a Cognito JWT authorizer. Two-way door: the demo household stays anonymous and read-only.

## Prioritized Remediation Plan

### Quick Wins (< 1 week) — "Do First" quadrant
| Finding | Action | SMART Goal | Owner Suggestion | Effort |
| --------- | -------- | ----------- | ----------------- | -------- |
| F-01 | Allowlist or remove `pdf_url`, redeploy, and check the raw bucket for unexpected `cdsco/*.pdf` objects | Fixed and tested in 2 days | Repository owner | 0.5 day |
| F-03 | Server-minted item ids; conditional put; presigned POST with size limit | Done in 5 days | Repository owner | 1-2 days |
| F-04 | Scope Step Functions, Textract, SES, Bedrock to ARNs; read-only evidence policy | Template merged in 5 days | Repository owner | 0.5 day |
| F-06 | HTTP API access log, Step Functions logging with retention, 5xx and KMS Sign alarms, GuardDuty on | Alarms live in 7 days | Repository owner | 1 day |
| F-09 | Signing key `Retain` for DeletionPolicy and UpdateReplacePolicy | Merged in 1 day | Repository owner | 1 hour |

### Foundation (1-4 weeks) — "Plan" quadrant
| Finding | Action | Phases | Effort | Dependencies |
| --------- | -------- | -------- | -------- | -------------- |
| F-02 | Cognito, JWT authorizer, household from claims | 1 pool and app login; 2 authorizer on routes; 3 retire header | 1-2 weeks | App change in Next.js |
| F-05 | Stage throttling now; CloudFront plus WAF next; split admin function | 1 throttle; 2 WAF; 3 split | 1 week | F-02 |
| F-07 | GitHub Actions deploy via OIDC, pip-audit, npm audit, CodeQL, PR review rule | 1 scanners; 2 pipeline; 3 signing | 2 weeks | none |
| F-08 | PITR, DynamoDB TTL, S3 lifecycle on uploads and claims | 1 PITR; 2 TTL; 3 lifecycle | 3 days | data inventory (L-04) |

### Strategic (1-3 months) — "Plan" quadrant (complex)
| Finding | Action | Phases | Effort | Dependencies |
| --------- | -------- | -------- | -------- | -------------- |
| F-10 | STRIDE model in Threat Composer; separate test account | 1 model; 2 second account; 3 pipeline per account | 1-2 months | F-07 |

### Delegate (batch & assign) — "Delegate" quadrant
| Finding | Action | Owner Suggestion | Effort |
| --------- | -------- | ----------------- | -------- |
| F-11, F-12 | Move agent instructions out of workload text or scope them; check history | Repository owner | 1 hour |
| L-01, L-02, L-04, L-05, L-06, L-07, L-08 | Bucket TLS policy and headers, Access Analyzer, data inventory, cfn-guard, SHA-pinned actions, SECURITY.md, hashed lock file | Repository owner | 1-2 days batched |

### Deferred — Revisit Next Iteration
- L-03 (customer managed keys per data class): low effort-to-value now; revisit when real user data arrives.

## Next Steps
1. Fix F-01 today: allowlist or remove `pdf_url` in `POST /ingest/run`, redeploy.
2. Make item ids server-side and add ownership conditions to puts (F-03).
3. Tighten the API role and turn on logs, alarms and GuardDuty (F-04, F-06).
4. Set the signing key to Retain before any stack change (F-09).
5. Start the Cognito authorizer work (F-02), and answer the Cannot Determine items (incident contacts, penetration testing, credential report).

Would you like me to:

- Deep-dive into a specific pillar with expanded analysis?
- Generate IaC templates to remediate a specific finding?
- Create a migration plan for a specific architectural change?
- Compare your workload against a specific WA Lens in detail?
- Turn these findings into guardrails (Config rules, alarms, permissions boundaries, SCPs, cfn-guard or CDK checks) that I deploy after you confirm and then test?
- Produce a WA Tool import for tracking in the AWS console? (Best practice IDs in this report come from the live framework and may not match the WA Tool's built-in lens.)
