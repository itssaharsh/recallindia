# CLAUDE.md — RecallIndia

Read `SPEC.md`, `DESIGN.md`, `UI-SPEC.md`, `DEMO_SCRIPT.md` before any task. They are the source of truth; for anything visual, `UI-SPEC.md` and `DESIGN.md` win.

## What this is
India publishes product recalls and drug-quality failures as PDFs and web forms nobody reads. RecallIndia turns them into a live feed + public API and tells a person the day something they own is on it, then drafts the claim and signs the evidence. Built for the WeMakeDevs × AWS First Commit hackathon (Sep 17–20 2026).

## Hard rules
- Build only what appears in `DEMO_SCRIPT.md` and `UI-SPEC.md`. No auth, no login, no settings pages. Households (X-Household header) are the only scoping; the `demo` household is read-only.
- Rules decide. Batch/serial/VIN range checks and date logic are deterministic Python; the claim letter is a Jinja2 template. Bedrock is blocked on this account and stays off (`BEDROCK_ENABLED=false`); never make a demo path depend on it.
- Never write the words "recalled" for a CDSCO NSQ hit (use "failed CDSCO quality test, <month> alert, row N") or "safe" (use "no match in N sources as of <time>").
- Every external call has a `DEMO_MODE=1` fixture path with the identical response shape. CI runs only in demo mode.
- Small commits, conventional messages (`feat:`, `fix:`, `chore:`). Commit after every prompt.
- Python 3.12 for Lambdas, `boto3`, `pytest`. Next.js 15 (App Router) + TypeScript + Tailwind for the app. Infra with AWS SAM (`template.yaml`). No other frameworks.
- Region: `ap-south-1`. AWS CLI and SAM always with `--profile firstcommit`, never the default profile.
- Secrets only in `.env` (gitignored); `.env.example` committed.
- When a task is done, end your message with `Report:` followed by what was built, what was NOT built, commands to verify, and any blocker.

## AI disclosure
This project was built with AI coding assistants (Claude Code / Claude). Listed in README under "AI tools used".

## Well-Architected review and the ingest URL rule (Nov 2026)
- The repository was reviewed with the Agent Toolkit `aws-well-architected-review` skill on 27 Nov 2026 (UTC); the reports are in `docs/well-architected/`. Its one Critical finding is fixed: the ingest path fetches only CDSCO's own https URLs.
- Every PDF download in the ingest path goes through `common.safe_fetch.fetch_allowed_pdf`. Never call `fetch_bytes` or `urllib` with a URL that came from a request, an event or a state machine input.
- A new source host is added to `ALLOWED_PDF_HOSTS` with a test in `backend/tests/test_ingest_url_allowlist.py`, never by loosening `check_pdf_url`.
- After a deploy, `make probe-live` (or `python3 scripts/ingest_url_probe.py <ApiUrl>`) must exit 0 (twelve hostile URLs, all refused).
- `GET /ingest/pdf` reads an object's first bytes and serves it only if it is a PDF (`common.s3.head_bytes`); a key's name is never proof of its contents.
- On a machine without the `firstcommit` profile (a build box with an instance role), build from a scratch copy with the `profile` line removed from `samconfig.toml` and a Python 3.12 venv first on `PATH` (the layer's Makefile runs `python3 -m pip`); do not commit that edit.
- A stored ingest file is never trusted: every reader of an object under `cdsco/` checks it against the SHA-256 its writer recorded in the Step Functions state (`common.stored_files`). Fetch downloads on every run; Textract only ever reads a private copy (`cdsco/textract/<random>.pdf`). A new step that reads a stored file passes its fingerprint on and checks it, with a test in `backend/tests/test_stored_file_checks.py`.
- A PDF notice id is `<MONTH>-cdsco_pdf-<row>` for CDSCO's central list and `<MONTH>-cdsco_pdf-<scope>-<row>` for any other list (`rows_to_notices(lab_scope=...)`, scope from `$.fetch`). Never change the central form: live ids depend on it.
- `POST /ingest/run` starts at most `INGEST_RUNS_PER_DAY` (default 50) runs per UTC day, counted in `meta#ingest_quota#<day>` (`dynamo.count_under_cap`); refused requests never count. Do not remove the cap to make a demo work: raise the variable.
- `PROJECT_MEMORY.md` and `TASKS.md` hold the working state for the Builder Center event and stay untracked.
