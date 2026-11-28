Order: workload-first, S01-S10 focus shards (application security, permissions, network, identity, data, detection, compute, classification), then the rest in manifest order; Cloud Foundations not in scope
S01 | security | SEC11 | SEC11-BP01 SEC11-BP02 SEC11-BP03 SEC11-BP04 | focus: public anonymous API, ingest URL allowlist, tests
S02 | security | SEC11 | SEC11-BP05 SEC11-BP06 SEC11-BP07 SEC11-BP08 | focus: CI, dependencies, manual SAM deploy
S03 | security | SEC03 | SEC03-BP01 SEC03-BP02 SEC03-BP03 SEC03-BP04 SEC03-BP05 | focus: Lambda roles, Resource "*", public/presigned access
S04 | security | SEC05 | SEC05-BP01 SEC05-BP02 SEC05-BP03 SEC05-BP04 | focus: HTTP API edge, no WAF, throttling
S05 | security | SEC02 | SEC02-BP01 SEC02-BP02 SEC02-BP03 SEC02-BP04 SEC02-BP05 | focus: X-Household, IAM roles, secrets
S06 | security | SEC08 | SEC08-BP01 SEC08-BP02 SEC08-BP03 SEC08-BP04 | focus: DDB/S3/KMS, household ownership
S07 | security | SEC09 | SEC09-BP01 SEC09-BP02 SEC09-BP03 | focus: TLS, presigned URLs, CORS
S08 | security | SEC04 | SEC04-BP01 SEC04-BP02 | focus: logging, alarms
S09 | security | SEC06 | SEC06-BP01 SEC06-BP02 SEC06-BP03 SEC06-BP04 SEC06-BP05 | focus: Lambda runtime, layer deps
S10 | security | SEC07 | SEC07-BP01 SEC07-BP02 SEC07-BP03 SEC07-BP04 | focus: household PII, lifecycle
S11 | security | SEC01 | SEC01-BP01 SEC01-BP02 SEC01-BP03 SEC01-BP04 | rest
S12 | security | SEC01 | SEC01-BP05 SEC01-BP06 SEC01-BP07 | rest
S13 | security | SEC10 | SEC10-BP01 SEC10-BP02 SEC10-BP03 SEC10-BP04 SEC10-BP05 | rest
