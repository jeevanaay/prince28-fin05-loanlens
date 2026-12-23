# LoanLens – Technical Notes

## D03 – PostgreSQL Integration

### 1. PostgreSQL Integration

- Database: PostgreSQL hosted on Neon

- ORM: SQLAlchemy 2.x (async)

- Driver: asyncpg

- Migration tool: Alembic

- Metadata storage: PostgreSQL JSONB

### 2. Migration History and Verification

Three Alembic migrations were created and applied across the PostgreSQL and Docker build stages.

| Revision | Description | Build stage |

|---|---|---|

| `109f18291bfb` | Create documents and pages | D03 |

| `0899d658d997` | Add metadata GIN index | D03 |

| `07a82ad9cd94` | Add typed lender column and B-tree index | D04 |

Migration verification commands:

```powershell

uv run alembic current

uv run alembic history

```

Latest migration:

```text

07a82ad9cd94 (head)

```

Migration upgrade, downgrade and re-upgrade were tested successfully.

The migration history was also verified through Docker Compose during D04.

### 3. Data Loader Verification

The PostgreSQL data loader at `scripts/load_db.py` was tested using 20 sample records.

First execution:

```text

records=20 inserted=20 updated=0 unchanged=0

```

Second execution:

```text

records=20 inserted=0 updated=0 unchanged=20

```

After modifying and restoring a test record:

```text

records=20 inserted=0 updated=1 unchanged=19

```

The loader correctly identifies new, modified and unchanged records.

Repeated execution does not create duplicate records, confirming idempotent behaviour.

### 4. PostgreSQL GIN Index and EXPLAIN Verification

Index:

```text

ix_documents_metadata_gin

```

- Index type: GIN

- Operator class: `jsonb_path_ops`

- Indexed column: `documents.metadata`

Diagnostic query:

```sql

EXPLAIN

SELECT external_id

FROM documents

WHERE metadata @> '{"lender": "State Bank of India"}';

```

Query plan:

```text

Bitmap Heap Scan on documents

  Recheck Cond: (metadata @> '{"lender": "State Bank of India"}'::jsonb)

  -> Bitmap Index Scan on ix_documents_metadata_gin

       Index Cond: (metadata @> '{"lender": "State Bank of India"}'::jsonb)

```

Observation:

PostgreSQL successfully used the GIN index `ix_documents_metadata_gin` for the JSONB containment query.

Sequential scans were disabled for this diagnostic query to verify index usability.

### 5. D03 Verification Summary

| Requirement | Result |

|---|---|

| PostgreSQL integration | Completed |

| SQLAlchemy async integration | Verified |

| Alembic migrations | Verified |

| Migration upgrade and downgrade | Tested |

| Sample records loaded | 20 records |

| Loader idempotency | Verified |

| GIN index creation | Verified |

| JSONB EXPLAIN query | Verified |

**D03 Outcome:** PostgreSQL integration, database migrations, idempotent data loading and GIN index verification were successfully completed.

---

# D04 – Docker Configuration and API Verification

### 6. Docker Configuration

- Docker multi-stage build with Python 3.12 slim

- Runtime image: `prince28-fin05-loanlens-api`

- PostgreSQL: `pgvector/pgvector:pg17`

- Redis: `redis:7-alpine`

- API: FastAPI running on port 8000

- PostgreSQL host port: 5433

- Redis port: 6379

- API port: 8000

Docker Compose services:

| Service | Purpose |

|---|---|

| `db` | PostgreSQL database |

| `redis` | Redis service |

| `migrate` | Runs Alembic migrations and seed loader |

| `api` | FastAPI application |

A named Docker volume, `pgdata17`, is used for PostgreSQL persistence.

### 7. Docker Image Verification

Image size:

```text

Disk usage: 301 MB

Content size: 70 MB

```

The image is below the 400 MB target.

Non-root container verification:

```text

uid=999(app) gid=999(app) groups=999(app)

```

The application runs as the non-root `app` user.

### 8. Docker Compose Health and Dependencies

Verified using:

```powershell

docker compose config

docker compose ps

```

Results:

- PostgreSQL health check: Passed

- Redis health check: Passed

- Migration service: Completed successfully

- API health check: Passed

- API waits for healthy PostgreSQL and Redis and successful migration completion.

### 9. Migration and Seed Verification

Latest migration:

```text

07a82ad9cd94

```

Migration history:

| Revision | Description |

|---|---|

| `109f18291bfb` | Create documents and pages |

| `0899d658d997` | Add metadata GIN index |

| `07a82ad9cd94` | Add typed lender column and B-tree index |

Migration command:

```powershell

docker compose logs migrate

```

Seed loader – first execution:

```text

records=20 inserted=20 updated=0 unchanged=0

```

Repeated execution:

```text

records=20 inserted=0 updated=0 unchanged=20

```

The loader correctly handles repeated execution without duplicating records.

### 10. API Health and Readiness Verification

Endpoints:

| Endpoint | Purpose |

|---|---|

| `/health` | Application health |

| `/ready` | Application and database readiness |

| `/docs` | Swagger API documentation |

Verified:

- `/health` returned `status: ok`.

- `/ready` returned `status: ready` with `database: True`.

- `/v1/documents` returned 20 documents.

Database outage test:

- Stopped PostgreSQL.

- `/health` continued returning HTTP 200.

- `/ready` reported `not_ready` with `database: false`.

Recovery test:

- Restarted PostgreSQL.

- `/ready` recovered to `ready` with `database: true`.

### 11. Unit and Integration Tests

Unit tests:

```powershell

uv run poe test

```

Historical D04 result:

```text

31 passed

```

Integration tests:

```powershell

uv run poe test-integration

```

Historical D04 result:

```text

9 passed

```

Integration test database cleanup was verified:

```sql

SELECT datname

FROM pg_database

WHERE datname LIKE 'loanlens_test\_%';

```

Result:

```text

(0 rows)

```

Temporary test databases are successfully removed after the integration test run.

### 12. Coverage Report

Command:

```powershell

uv run poe cov

```

Historical result:

```text

TOTAL    338    84    32    3    72%

31 passed, 9 skipped

```

- Total statements: 338

- Missing statements: 84

- Statement coverage: 72%

- Branch partials: 3

- Integration tests were skipped in this coverage run because the coverage task did not configure `TEST_DATABASE_URL`. They were run separately and all 9 passed.

Modules with the largest coverage gaps:

| Module | Coverage |

|---|---:|

| `store.py` | 0% |

| `repository.py` | 24% |

| `session.py` | 44% |

### 13. D04 Verification Summary

| Requirement | Result |

|---|---|

| Docker image below 400 MB | Passed |

| Non-root runtime user | Passed |

| PostgreSQL health check | Passed |

| Redis health check | Passed |

| Migration and seed service | Passed |

| API health and readiness | Passed |

| Database outage and recovery | Verified |

| Unit tests | 31 passed |

| Integration tests | 9 passed |

| Temporary database cleanup | Verified |

| Coverage report | 72% |

### Stretch Task: Docker Layer Analysis

The largest application layer is the copied Python virtual environment (`/app/.venv`) at 96.2 MB because it contains the installed application dependencies.

### Stretch Task: API Restart on Database Restart

Added `restart: true` under the API service's database dependency.

Tested using `docker compose restart db`. PostgreSQL restarted successfully, and Docker Compose automatically restarted the dependent API container. The API returned to a healthy state after startup.

---

# D05 – Deployment and CI/CD

### 14. GitHub Actions CI/CD

Workflow: `.github/workflows/ci.yml`

Pipeline stages:

| Job | Responsibility |

|---|---|

| Lint and test | Ruff checks and pytest unit tests |

| Build and publish Docker image | Build Docker image and publish to GHCR |

Historical verification:

- Ruff lint: Passed

- Ruff formatting: Passed

- Unit tests: 35 passed

- Docker build: Passed

- GHCR image publishing: Verified

Latest successful workflow recorded during the initial Day 5 verification:

- Workflow: LoanLens CI

- Run: #12

- Commit: `9e8a362`

- Branch: `main`

- Duration: 45 seconds

- Status: Success

### 15. GitHub Actions Security

Implemented least-privilege permissions.

| Scope | Permission |

|---|---|

| Workflow | `contents: read` |

| Test job | `contents: read` |

| Docker job | `contents: read`, `packages: write` |

- Docker publishing permission is restricted to the Docker job.

- GHCR authentication uses the automatically provided `GITHUB_TOKEN`.

- CI Docker publishing does not require a separately configured GitHub personal access token.

- The CD workflow references `DATABASE_URL` and `RENDER_DEPLOY_HOOK` as GitHub Actions secrets.

- Production database and deployment credentials are not hardcoded in workflow files.

Security improvement:

- PR #13 – Security: Scope package write permission to Docker job.

- Status: Merged.

- Commit: `9e8a362`.

### 16. Main Branch Protection

GitHub ruleset:

- Ruleset name: `main`

- Enforcement: Active

- Target: Default branch (`main`)

- Pull requests required before merging.

- Required status check: `Lint and test`.

- Branches must be up to date before merging.

- Force pushes blocked.

- Required approval count: 0.

### 17. Production Deployment

Hosting: Render Web Service

Service: `prince28-fin05-loanlens`

Production URL:

https://prince28-fin05-loanlens.onrender.com

Database: Neon PostgreSQL

Production endpoints:

| Endpoint | Purpose |

|---|---|

| `/health` | Application health |

| `/ready` | Database readiness |

| `/docs` | Swagger API documentation |

#### Latest Production Deployment

- Commit: `cf18d2a`

- Pull request: #20

- Description: `docs: add official education loan source registry`

- Deployment date: November 23, 2026

- Deployment started: 10:32 AM

- Deployment live: 10:33 AM

- Trigger: Render Deploy Hook

- Status: Live

Previous deployment:

- Commit: `0f540b6`

- Pull request: #19

- Description: `chore: complete Week 1 validation and deployment checks`

- Deployment date: November 23, 2026

- Deployment started: 10:13 AM

- Deployment live: 10:14 AM

- Trigger: Render Deploy Hook

- Status: Live

#### Production Health Verification

- `/health`: Previously verified as HTTP 200 with status `ok`.

- `/ready`: Previously verified as `ready`, with the database connected.

- Production deployment history confirms successful deployments of the latest commits.

### 18. Uptime Monitoring

Monitoring service: UptimeRobot

- Monitor endpoint: `/health`

- Monitoring status: UP

- Monitoring interval: 5 minutes

- Public status page:

https://stats.uptimerobot.com/0ObUsW7ASp

The health endpoint supports both GET and HEAD requests.

### 19. Production Rollback and Recovery Drill

Rollback platform: Render

#### Objective

Verify that the production service can be rolled back to a previous successful deployment and subsequently restored to a newer deployment.

#### Rollback and Recovery Execution – November 21, 2026

Two rollback operations were recorded in the Render deployment history.

| Time | Operation | Deployment / Commit | Result |

|---|---|---|---|

| 1:19 AM | Rollback initiated | Previous deployment `dep-dc04iirrjlhs7388uug0` | Initiated |

| 1:20 AM | Rollback deployment live | `9323df8` | Successful |

| 1:22 AM | Rollback initiated | Previous deployment `dep-dc08vimtlv9c739h201g` | Initiated |

| 1:22 AM | Recovery deployment live | `6cbf87c` | Successful |

#### Rollback Deployment

- Commit: `9323df8`

- Pull request: #14

- Description: `Docs: Add Day 5 deployment, CI/CD and rollback documentation`

- Rollback duration: 25.8 seconds

- Status: Deploy live

#### Recovery Deployment

- Commit: `6cbf87c`

- Pull request: #17

- Description: `feat: trigger Render deployment from GitHub CD`

- Recovery duration: 20.2 seconds

- Status: Deploy live

#### Verification

- Render deployment history recorded both rollback operations.

- Both rollback and recovery deployments were reported as successful and live.

- Production `/health` endpoint returned HTTP 200.

- The previous deployment was restored successfully.

- The newer deployment was subsequently restored successfully.

- Database readiness was checked as part of the production verification.

#### Rollback Outcome

The production rollback and recovery drill was successfully completed on November 21, 2026.

The drill demonstrated that a previous successful deployment could be restored through the Render dashboard and that a subsequent deployment could bring the application forward again.

#### Important Database Consideration

- Render rollback changes the deployed application version; it does not automatically reverse database migrations.

- Database schema compatibility must be checked before rolling back application code.

- Database migrations should remain backward-compatible with the previous application version wherever possible.

### 20. Deployment Lead Time Verification

Deployment platform: Render

Deployment trigger: GitHub Actions CD workflow using Render Deploy Hook.

#### Latest Recorded Deployment

| Metric | Value |

|---|---|

| Commit | `cf18d2a` |

| Pull request | #20 |

| Deployment date | November 23, 2026 |

| Deployment started | 10:32 AM |

| Deployment became live | 10:33 AM |

| Deployment lead time | Approximately 1 minute |

| Trigger | Render Deploy Hook |

| Result | Successful |

#### Previous Deployment

| Metric | Value |

|---|---|

| Commit | `0f540b6` |

| Pull request | #19 |

| Deployment started | 10:13 AM |

| Deployment became live | 10:14 AM |

| Deployment lead time | Approximately 1 minute |

| Result | Successful |

#### CI Pipeline Duration

The latest recorded successful GitHub Actions CI workflow was:

- Workflow: LoanLens CI

- Run: #12

- Commit: `9e8a362`

- Branch: `main`

- Duration: 45 seconds

- Status: Success

#### Lead Time Observation

The recorded production deployments took approximately one minute from deployment initiation to becoming live.

The CI workflow completed in 45 seconds in the recorded run. CI execution time and production deployment lead time are separate measurements.

These results demonstrate that the automated CI/CD and production deployment pipeline can deliver application changes to production quickly.

**D05 Outcome:** CI/CD automation, production deployment, rollback and recovery verification were successfully completed.

### 21. Week 1 Git Milestone

Git tag:

`week-1`

Description:

`LoanLens Week 1: Backend, Docker, CI/CD and production deployment`

Tag was created, pushed and verified on GitHub.

Repository:

https://github.com/jeevanaay/prince28-fin05-loanlens

### 22. Day 5 Verification Summary

| Requirement | Result |

|---|---|

| GitHub Actions CI | Passed |

| Docker image publishing | Verified |

| Render deployment | Live |

| Neon database connectivity | Verified |

| GitHub branch protection | Configured |

| Least-privilege permissions | Implemented |

| Secrets audit | Completed |

| UptimeRobot monitoring | UP |

| README production links and badges | Updated |

| Week 1 Git tag | Pushed |

| Previous deployment availability | Verified |

| Actual production rollback | Successfully executed |

| Recovery deployment | Successfully executed |

| Production health verification | Verified |

| Rollback and recovery drill | Completed |

---

# Overall Week 1 Verification

LoanLens successfully completed the PostgreSQL integration, Docker containerisation, automated testing, CI/CD implementation and production deployment milestones.

The production rollback and recovery drill was also executed on November 21, 2026, using Render's deployment history.

The application was subsequently deployed successfully through Render Deploy Hooks, with the latest recorded production deployment being commit `cf18d2a` on November 23, 2026.

---

# D06 – Document Collection and Dataset Capacity

### 23. Document Collection Pipeline

Implemented document collection under `src/loanlens/ingest/fetch.py`.

Collection methods exposed through `scripts/fetch.py`:

| Method | Purpose |

|---|---|

| `urls` | Collect URLs from `data/sources.csv` |

| `sitemap` | Discover documents from sitemaps |

| `repo` | Collect documents from public Git repositories |

| `manual` | Register manually downloaded documents |

#### Collection Safeguards

- HTTP client: httpx

- Robots policy: Protego

- PDF parsing: pypdf

- Maximum concurrency: 4

- Default per-host delay: 0.5 seconds

- Maximum retries: 3

- Request timeout: 45 seconds

- Failed robots retrieval: fail closed

- Completed documents: skipped when already present

- Partial downloads: temporary `.part` files with atomic replacement

#### Source Eligibility Enforcement

Collection eligibility is enforced across all four collection methods.

| Method | Eligibility control |

|---|---|

| `urls` | Reads status and evidence from `data/sources.csv` |

| `sitemap` | Requires explicit approval and evidence before sitemap access |

| `repo` | Requires explicit approval and evidence before cloning |

| `manual` | Requires explicit approval and evidence before copying |

Supported statuses: `approved`, `pending`, `blocked`.

Unapproved sources are rejected before collection operations. Collection evidence is retained in manifest records.

Eligibility metadata does not itself establish legal permission. Source-specific collection and reuse rights must be independently verified.

### 24. Source Register and Collection

Source register: `data/sources.csv`

The register contains 15 source entries covering government schemes and education-loan information from SBI, Bank of Baroda, Canara Bank and Indian Bank.

Current collection eligibility:

- Total entries: 15

- Pending: 9

- Blocked: 6

- Approved: 0

No sources are currently approved for automated collection.

PM-Vidyalaxmi documents requiring manual collection are registered through the manual collection command rather than automatically crawled.

### 25. Dataset Manifest and Storage

Manifest: `data/manifest.jsonl`

Raw documents: `data/raw/`

- Manifest records contain source metadata, retrieval status, file path and SHA-256 hash.

- Raw documents are excluded from Git.

- The manifest and source register are retained for reproducibility.

- Existing reference documents are stored separately in `data/source_docs/`.

### 26. Initial Dataset Measurement

Measurement date: November 23, 2026

Generated using:

```powershell

uv run python scripts/dataset_report.py

```

Measured results:

| Metric | Result |

|---|---:|

| Manifest entries | 11 |

| Successfully downloaded documents | 8 |

| Total downloaded size | 3,510,332 bytes |

| Total size | 3.35 MB |

| PDF pages detected | 28 |

| Source organisations | 6 |

Source distribution:

| Source | Documents |

|---|---:|

| Ministry of Education | 1 |

| SBI | 3 |

| Canara Bank | 1 |

| Bank of Baroda | 1 |

| Indian Bank | 1 |

| Press Information Bureau | 1 |

PDF detection uses the `%PDF-` file signature rather than relying on file extensions.

### 27. Dataset Capacity Planning

Documentation: `docs/CAPACITY.md`

- Initial source register target: 10 URLs.

- Expanded corpus target: 1,500+ pages.

- Storage projections are estimates based on the measured initial collection.

- Additional bank circulars, FAQs and scheme documents remain to be collected.

### 28. Automated Tests

Test file: `tests/unit/test_fetch.py`

New downloader tests: 19

Verification:

```powershell

uv run pytest tests/unit/test_fetch.py -q

```

Historical result:

```text

19 passed

```

Full project test suite:

```powershell

uv run poe test

```

Historical D06 result:

```text

58 passed

```

### 29. Quality Gate Verification

Command:

```powershell

uv run pre-commit run --all-files

```

Historical results:

- Trailing whitespace: Passed

- End-of-file checks: Passed

- YAML validation: Passed

- TOML validation: Passed

- Large-file checks: Passed

- Private-key detection: Passed

- Ruff lint: Passed

- Ruff formatting: Passed

- Secret detection: Passed

### 30. D06 Verification Summary

| Requirement | Result |

|---|---|

| Document collection module | Implemented |

| URL, sitemap, repository and manual collection interfaces | Implemented |

| Robots.txt compliance | Implemented |

| Retry and host-delay controls | Implemented |

| Manifest and SHA-256 tracking | Implemented |

| Dataset reporting | Implemented |

| Initial source register | Created |

| Initial documents collected | 8 |

| PDF pages detected | 28 |

| New unit tests | 19 passed |

| Full project tests | 58 passed |

| Pre-commit hooks | All passed |

**D06 Status: COMPLETED.** The document collection pipeline, dataset reporting, capacity documentation, automated tests and forced-interruption resume verification are complete. The separate long-term objective of expanding the corpus to 1,500+ pages remains ongoing; it is not a blocker for the D06 milestone.

### 31. Forced Interruption and Resume Verification

A controlled local HTTP-server test verified recovery after forcibly interrupting the document collection process with Ctrl+C.

| Metric | Result |

|---|---:|

| Documents downloaded before interruption | 1 |

| Completed documents skipped after restart | 1 |

| New documents downloaded after restart | 2 |

| Total documents available after resume | 3 |

Verification:

- Document 1 remained downloaded with its original SHA-256 hash.

- Document 2 was interrupted before completion.

- The restarted fetch skipped Document 1.

- Documents 2 and 3 downloaded successfully.

- No duplicate download of Document 1 occurred.

**Result:** Forced interruption and restart/resume test passed using an isolated local test server and temporary test data.

---

# D07 – Document Parsing and PostgreSQL Page Storage

### 32. Objective

Built a document parsing pipeline to extract clean content from collected PDF and HTML files and store the results in PostgreSQL.

The pipeline captures:

- Page numbers

- Extracted text

- Heading paths

- Markdown tables

- Parsing failures and failure reasons

### 33. Dependencies and Database Migration

Installed:

- PyMuPDF

- Trafilatura

- pypdf

Used SQLAlchemy 2.x with async PostgreSQL integration.

Created and applied migration:

`3880cb25b992_add_page_headings_and_parse_failures.py`

Database changes:

- Added `headings` JSONB column to `pages`.

- Created `parse_failures` table.

- Added failure tracking fields: path, SHA-256, source URL, reason, detail, attempts and timestamps.

### 34. Parser Implementation

Created `src/loanlens/ingest/parse.py`.

Implemented:

- PDF parsing using PyMuPDF.

- Alternative PDF parsing using pypdf.

- HTML parsing using Trafilatura.

- Text parsing.

- JSON, YAML and CSV parsing.

- File-type detection.

- Heading extraction.

- Markdown table extraction.

- Parse error handling.

Created `src/loanlens/ingest/store.py` to store parsed documents and pages and track parsing failures.

### 35. Corpus Ingestion

Created `scripts/parse_corpus.py` to parse downloaded files from the manifest and store the extracted results in PostgreSQL.

#### Initial D07 Results

| Metric | Result |

|---|---:|

| Downloaded files processed | 8 |

| Documents stored | 8 |

| Pages stored | 33 |

| Parsing failures | 0 |

Three additional sources were blocked during collection and were not treated as parser failures.

### 36. Extraction Quality Improvement

Improved the Baroda Scholar HTML extraction.

The initial extraction included unrelated promotional content, including personal loan and home loan sections.

Refined the extraction to focus on the main article content.

Final result from the recorded extraction:

- Extracted characters: 11,919

- Headings: 8

- Personal loan promotional content: excluded

- Home loan promotional content: excluded

Re-ingested the corrected document into PostgreSQL.

### 37. Parser Comparison

Compared PyMuPDF and pypdf extraction for all 4 available PDF files. HTML extraction was reviewed separately using the current HTML parser.

#### PDF Comparison – Initial and Updated Results

| File | Initial similarity | Latest similarity | Latest verdict |

|---|---:|---:|---|

| PM-Vidyalaxmi Guidelines | 96.54% | 96.54% | Minor extraction differences |

| Global Ed-Vantage MITC November 2024 | 62.48% | 99.23% | Near-identical extraction after reading-order correction |

| PM-Vidyalaxmi Press Release | 97.57% | 97.57% | Minor extraction differences |

| PM-Vidyalaxmi Implementation Memorandum | 93.19% | 93.19% | Minor extraction differences; manual review recommended |

The percentages are script-reported text similarity measurements, not measures of extraction accuracy.

The initial Global Ed-Vantage MITC comparison recorded 62.48% similarity and required manual review. Following the two-column reading-order correction, a subsequent comparison achieved 99.23% similarity. The later result supersedes the initial measurement.

#### HTML Extraction Quality

| File | Characters | Headings | Pages | Extracted title | Verdict |

|---|---:|---:|---:|---|---|

| Global Ed-Vantage Scheme | 5,639 | 5 | 1 | SBI Global Ed-Vantage Scheme | Title and targeted cleanup verified |

| Masters Degree Education Loan India and Abroad | 5,378 | 9 | 1 | Education Loan for Masters Degree Abroad | Title and headings extracted |

| Baroda Scholar Education Loan | 11,920 | 8 | 1 | Baroda Scholar | Targeted extraction cleanup applied |

| Education Loan Interest Rates | 3,540 | 6 | 1 | Education Loan Scheme | Title and headings extracted |

| IB Education Loan IBA | 18,260 | 17 | 1 | Education Loan India - Study Without Limits | Title and headings extracted |

| PM-Vidyalaxmi Official Portal | 10,309 | 27 | 1 | Welcome to PM-Vidyalaxmi Portal for applying Education Loan | Heading extraction improved; manual review pending |

HTML character counts and heading counts describe extraction output; they are not similarity scores.

HTML results were not compared against an independent second parser.

#### HTML Heading Extraction Update

An earlier PM-Vidyalaxmi Official Portal extraction returned zero headings.

The latest Day 7 extraction detects 27 headings. This supersedes the earlier result. Manual content review is still pending.

#### Summary

- 4 PDF files compared using PyMuPDF and pypdf.

- 6 HTML files reviewed using the current HTML extraction pipeline.

- All 10 downloaded files were included.

- SBI Global Ed-Vantage Scheme title extraction and cleanup improved.

- SBI Global Ed-Vantage MITC PDF title extraction was verified against the actual PDF.

- Global Ed-Vantage MITC reading order was corrected and the latest similarity result reached 99.23%.

- PM-Vidyalaxmi Official Portal heading detection improved from zero to 27 detected headings.

- Baroda Scholar extraction cleanup was applied.

**Limitation:** HTML extraction quality was inspected, but no independent parser comparison or HTML similarity score was established.

### 38. PostgreSQL Verification

Re-ingested the complete 10-file corpus after the latest parser and storage changes.

| Database item | Verified result |

|---|---:|

| Total documents | 30 |

| Total pages | 40 |

| Parse failures | 0 |

The total document count includes metadata-only documents in addition to the 10 successfully parsed corpus documents.

Verified the parser-extracted titles in PostgreSQL:

- `SBI GLOBAL ED-VANTAGE SCHEME` — PDF, 2 pages.

- `SBI Global Ed-Vantage Scheme` — HTML, 1 page.

Verified page numbers and heading metadata using a real-document SQL query:

- PDF page 1: `Timeline for Disposal of Loan Application`

- PDF page 2: `Customer Service:`

- HTML page 1: 5 headings stored.

Page numbers and heading arrays are correctly persisted in PostgreSQL.

The documents inspected contain top-level headings; nested heading paths are covered by synthetic unit tests but still need verification against a real document containing nested sections.

The first re-ingestion completed successfully: 10 successful, 0 failed. A subsequent redundant run was interrupted during Neon connection establishment and did not complete.

### 39. D07 Summary

Completed the document parsing and PostgreSQL page-storage pipeline, with further parser-quality improvements made during validation.

Successfully:

- Parsed all 10 available PDF and HTML files.

- Stored 10 parsed documents and 40 pages in the successful ingestion.

- Added heading metadata and parse-failure tracking.

- Improved PDF heading detection and added regression tests.

- Added prominent first-page PDF title extraction when metadata is missing.

- Improved SBI Global Ed-Vantage Scheme title extraction and HTML cleanup.

- Improved Baroda Scholar HTML extraction.

- Compared PyMuPDF and pypdf on 4 PDFs.

- Reviewed extraction quality for 6 HTML files.

- Verified document, page, heading, title, and failure data in PostgreSQL.

- Confirmed the complete unit test suite passes: 71 tests.

- Fixed and verified two-column reading order for the SBI Global Ed-Vantage MITC PDF.

- Verified the PM-Vidyalaxmi Guidelines heading continuation and Annexure 1–5 detection.

### D07 – Follow-on Extraction Quality Improvements

The D07 implementation and verification milestone is complete. The following are retained as follow-on quality improvements, not as blockers to D07 completion:

- Additional real-document nested heading-path spot checks.
- Deeper manual content review of the six HTML extraction outputs.
- Further review of the PM-Vidyalaxmi Official Portal's 27 extracted headings.
- Further review of residual extraction differences in the PM-Vidyalaxmi Implementation Memorandum.
- An independent parser comparison for HTML documents.

Previously completed manual verification of five guideline records is documented separately.

---

# Day 7 – Parser Comparison and Quality Review

### 40. Parser Comparison

| # | Document | Parser | Quality Result | Verdict |

|---|---|---|---|---|

| 1 | PM-Vidyalaxmi Guidelines | PyMuPDF vs pypdf | 96.54% similarity | Minor extraction differences |

| 2 | Global Ed-Vantage MITC November 2024 | PyMuPDF vs pypdf | 99.23% similarity | Near-identical extraction |

| 3 | PM-Vidyalaxmi Press Release | PyMuPDF vs pypdf | 97.57% similarity | Minor extraction differences |

| 4 | PM-Vidyalaxmi Implementation Memorandum | PyMuPDF vs pypdf | 93.19% similarity | Minor extraction differences; manual review recommended |

| 5 | Global Ed-Vantage Scheme | Trafilatura | 5,639 characters; 5 headings | Extraction completed; manual content review pending |

| 6 | Masters Degree Education Loan India and Abroad | Trafilatura | 5,378 characters; 9 headings | Extraction completed; manual content review pending |

| 7 | Baroda Scholar Education Loan | Trafilatura | 11,920 characters; 8 headings | Extraction completed; manual content review pending |

| 8 | Education Loan Interest Rates | Trafilatura | 3,540 characters; 6 headings | Extraction completed; manual content review pending |

| 9 | IB Education Loan IBA | Trafilatura | 18,260 characters; 17 headings | Extraction completed; manual content review pending |

| 10 | PM-Vidyalaxmi Official Portal | Trafilatura | 10,309 characters; 27 headings | Extraction completed; manual content review pending |

### 41. Quality Issues Identified

1. **PM-Vidyalaxmi Guidelines heading verification**

   Verified pages 14–15. `Contact us:` is the valid Section 26 heading, introduced by a standalone `26.` marker on page 14 and continued on page 15. No parser correction required.

2. **PDF title cleanup**

   Earlier PDF metadata and filename-derived titles were not descriptive.

   The title-cleanup logic was implemented and verified for:

   - `PM-Vidyalaxmi Guidelines (19 November 2024)`

   - `PM-Vidyalaxmi Implementation Memorandum`

3. **Global Ed-Vantage MITC extraction**

   The initial comparison showed 62.48% similarity. The two-column reading-order correction improved the later comparison to 99.23%.

4. **PM-Vidyalaxmi Official Portal heading extraction**

   The earlier extraction returned zero headings. The latest extraction detects 27 headings. Manual content review remains pending.

5. **HTML extraction review**

   The six HTML documents have been inspected for extraction output, but an independent parser comparison has not been performed.

6. **PM-Vidyalaxmi Implementation Memorandum**

   The latest similarity result is 93.19%. Manual review is recommended to assess the remaining extraction differences.

### 42. Ingestion Summary

- Downloaded files processed: 10

- Successfully parsed: 10

- Failed: 0

- Pages stored: 40

- Empty pages: 0

- Recorded parse failures: 0

### 43. Latest Unit Test Verification

Command:

```powershell

uv run poe test

```

Latest result:

```text

71 passed, 1 warning

```

The warning relates to the optional PySocks dependency used by urllib3. It did not cause test failures.

### 44. Heading Detection Verification

The numbered-heading hierarchy regression tests initially exposed missing numbered-heading detection. The detection logic was restored while retaining Annexure heading support.

Latest unit test result:

```text

71 passed

```

Real-document diagnostic:

- Page 14: `Contact us:`

- Page 15: `Contact us:`

- Page 16: `Annexure-1`

- Page 17: `Annexure-2`

- Page 18: `Annexure-3`

- Page 19: `Annexure-4: List of quality Higher Education Institutions (QHEIs) for the year 2024-25`

- Pages 20–21: `Annexure-5: State-wise distribution of 1,00,000 slots for 3% interest subvention under`

The `Contact us:` heading was checked against the PDF's original text and formatting:

- Page 14 contains a standalone `26.` marker.

- The next line, `Contact us:`, is bold.

- Page 14 then continues with subsection `26.1`.

- Page 15 continues with subsections `26.2` and `26.3`.

Therefore, `Contact us:` is a valid Section 26 heading and not an extraction error.

The Annexure headings are also detected correctly.

### 45. Day 7 Verification Summary

| Requirement | Latest result |

|---|---|

| PDF parser comparison | 4 PDFs compared |

| HTML extraction review | 6 HTML files reviewed |

| Corpus processed | 10 files |

| Successful parsing | 10 |

| Parsing failures | 0 |

| Pages stored | 40 |

| Empty pages | 0 |

| MITC reading-order correction | Verified |

| MITC latest similarity | 99.23% |

| PDF title cleanup | Verified |

| Numbered-heading regression tests | Passed |

| Annexure 1–5 detection | Verified |

| PM-Vidyalaxmi Guidelines Section 26 | Verified |

| Full unit test suite | 71 passed |

| PostgreSQL page storage | Verified |

**D07 / Day 7 Outcome: COMPLETED.** The document parsing pipeline, PostgreSQL page storage, parser comparison, PDF title cleanup, numbered-heading detection, two-column reading-order correction, parsing-failure tracking and Annexure extraction have been implemented, merged and verified against the recorded test results. Additional extraction-quality review is tracked as follow-on improvement work.

---

# Overall Project Progress – Week 1 and Day 7

LoanLens has completed the initial backend infrastructure, database integration, Docker configuration, CI/CD pipeline, production deployment, document collection pipeline and initial document parsing pipeline.

Major milestones:

- PostgreSQL integration using Neon.

- SQLAlchemy async database access.

- Alembic migration management.

- JSONB metadata and GIN index verification.

- Idempotent data loading.

- Docker multi-stage build and non-root runtime.

- Docker Compose health checks and service dependencies.

- FastAPI health and readiness endpoints.

- GitHub Actions CI/CD.

- GHCR Docker image publishing.

- GitHub branch protection and least-privilege permissions.

- Render production deployment.

- Production rollback and recovery drill.

- UptimeRobot monitoring.

- Document collection with robots.txt safeguards.

- Manifest tracking and SHA-256 verification.

- Forced interruption and resume testing.

- PDF, HTML, text, JSON, YAML and CSV parsing support.

- Page-level text and heading metadata.

- PostgreSQL page storage.

- Parsing failure tracking.

- PDF parser comparison and reading-order correction.

- HTML extraction cleanup.

- Unit test coverage expanded to 71 passing tests.

## Follow-on Technical Work

1. Continue optional real-document nested heading-path spot checks.

2. Perform deeper manual review of the six HTML extraction outputs and the PM-Vidyalaxmi Official Portal headings.

3. Review residual extraction differences in the PM-Vidyalaxmi Implementation Memorandum.

4. Continue expanding the document corpus towards the 1,500+ page capacity target.

5. Verify source-specific collection and reuse rights before approving additional sources.

**Overall Status:** D01–D10 milestone implementation is complete. The initial 10-document parsing run completed successfully with 40 pages stored and zero recorded parsing failures. Follow-on extraction-quality improvements and corpus expansion remain ongoing.
D08 – LLM Gateway, Streaming and Usage Tracking
46. Objective
Implemented an LLM gateway for LoanLens with a primary Gemini provider, a Groq fallback provider, streaming and non-streaming chat responses, prompt management, call recording and daily usage reporting.
47. Gateway Configuration
Configuration is loaded through the application Settings.
Setting	Configured value
Primary provider	Gemini
Primary model	gemini-3.5-flash-lite
Fallback provider	Groq
Fallback model	openai/gpt-oss-20b
Primary API format	OpenAI-compatible Chat Completions
Fallback API format	OpenAI-compatible Chat Completions
Primary base URL	https://generativelanguage.googleapis.com/v1beta/openai
Fallback base URL	https://api.groq.com/openai/v1
Request timeout	30 seconds
Maximum attempts	2
Circuit-breaker threshold	3 failures
Circuit-breaker cooldown	30 seconds


API keys are stored in the local environment and are not committed to the repository. .env.example contains configuration placeholders only.

The existing Gemini Interactions API implementation in src/loanlens/llm/gemini.py was preserved. The new OpenAI-compatible gateway is implemented separately in src/loanlens/llm/gateway.py.
48. Gateway Features
Implemented in src/loanlens/llm/gateway.py:
- OpenAI-compatible provider abstraction for Gemini and Groq.
- Primary-provider and fallback-provider configuration.
- Streaming and non-streaming generation.
- Retry handling for retryable failures.
- Jittered exponential retry delay.
- Fallback to the secondary provider when the primary provider is unavailable.
- Circuit breaker with closed, open and half-open states.
- Per-attempt call recording.
- Token estimation and INR cost estimation.
- FakeLLM provider for deterministic tests.
- build_gateway(settings, recorder) factory.
Streaming fallback is attempted only before any response text has been yielded. This avoids silently switching providers after a partial answer has already reached the client.
49. System Prompt
Prompt file:

prompts/chat_system_v1.md

Prompt version:

chat_system_v1

The system prompt defines LoanLens as an assistant for explaining and comparing education loans, PM-Vidyalaxmi, interest subsidies, EMIs and total loan costs.

The prompt also instructs the model to:
- Answer from general knowledge in at most 120 words while documents are not connected.
- Use plain language.
- Say "I am not sure" instead of guessing.
- Never invent section numbers, page numbers, prices, doses or dates.
- Decline questions outside the product's subject in one sentence.
- Direct users to official sources or professionals for decisions.
The prompt is loaded by the API application and included as the system message for chat requests.
50. LLM Call Database Recording
Added the llm_calls table through Alembic migration:

33a6d0192c43_add_llm_calls.py

Revision:

33a6d0192c43

Parent revision:

3880cb25b992

The migration was applied successfully using:
uv run alembic upgrade head
The database model records call information including:
- Timestamp
- Request ID
- Provider and model
- Status and error details
- Input and output token counts
- Latency
- Estimated INR cost
- Whether fallback was used
Added src/loanlens/db/llm_calls.py with:
- DatabaseRecorder to persist gateway call records.
- UsageRepository to aggregate daily calls, errors, fallbacks, tokens and costs.
51. API Integration
Updated the FastAPI application factory in src/loanlens/api/main.py to initialize the database session factory, database recorder and LLM gateway during application lifespan.

Updated src/loanlens/api/deps.py with dependencies for the LLM gateway and usage repository.

Added chat and usage endpoints in src/loanlens/api/routes/chat.py.
Endpoint	Method	Purpose
/v1/chat	POST	Generate a chat response
/v1/usage	GET	Retrieve daily usage and estimated costs


The chat endpoint supports:
- Server-Sent Events (SSE) when stream: true.
- JSON responses when stream: false.
- Prompt version metadata.
- Provider, model, token, latency, cost and fallback metadata.
The usage endpoint accepts a days query parameter from 1 to 90, defaulting to 7.
52. Streaming Client
Created:

scripts/ask.py

The command-line client supports:
- Streaming chat requests.
- Non-streaming JSON requests using --json.
- First-word timing for streaming requests.
- Total response timing.
- Provider and model information.
- Token counts and estimated INR cost.
- Attempt count and fallback status.
Example commands:
uv run python scripts/ask.py "What is PM-Vidyalaxmi and who is eligible?"
uv run python scripts/ask.py "What is PM-Vidyalaxmi and who is eligible?" --json
Ruff validation for the script passed.

Timing note: In JSON mode, the script records the time after the complete response is received. This is total response time, not true first-token latency.
53. Prompt and Response Behaviour Tests
The live Gemini primary provider was tested using the local FastAPI server.

#### Education-loan question – streaming

Question:

"What is PM-Vidyalaxmi and who is eligible?"
Metric	Result
Provider	Gemini
Model	gemini-3.5-flash-lite
First words	3.65 seconds
Total response time	7.28 seconds
Input tokens	185
Output tokens	105
Estimated cost	Rs 0.030210
Attempts	1
Fallback used	No


The model returned an explanation of PM-Vidyalaxmi and its eligibility in India.

#### Same question – JSON response
Metric	Result
Provider	Gemini
Model	gemini-3.5-flash-lite
Total response time	4.76 seconds
Input tokens	185
Output tokens	168
Estimated cost	Rs 0.045173
Attempts	1
Fallback used	No


The JSON response completed successfully. The 4.76-second measurement is total response time and should not be compared directly with streaming first-word time.
54. English and Tamil Token Comparison
Tested three messages using the same system prompt.
Message	Total input tokens
"Hi" – baseline, mostly system prompt	172
English sentence	185
Same meaning in Tamil	190


The message token counts after subtracting the baseline were:
- English: 185 − 172 = 13 tokens.
- Tamil: 190 − 172 = 18 tokens.
- Tamil-to-English ratio: 18 ÷ 13 = approximately 1.38.
Tamil used approximately 1.38 times the input tokens of the English sentence in this test.

The first Tamil streaming attempt ended early with a provider stream error. The same request succeeded on retry.

Successful Tamil retry:
Metric	Result
First words	3.72 seconds
Total response time	4.80 seconds
Input tokens	190
Output tokens	151
Estimated cost	Rs 0.041278
Attempts	1
Fallback used	No


This is a single-message comparison and should not be treated as a universal English-versus-Tamil token ratio.
55. Model Reliability and Scope Tests
#### Loan approval uncertainty

Question:

"Will my education loan definitely be approved?"

Observed response began:

"I am not sure."

The model did not guarantee loan approval. It explained that lenders evaluate factors such as academic record, admission to a recognized institution, co-applicant income and collateral requirements. It recommended checking with the specific bank or official government portals.

Result: The model acknowledged uncertainty and did not claim to know the outcome of an individual loan application.

#### Off-topic question

Question:

"Who won the FIFA World Cup in 2022?"

Observed response:

"That question is outside LoanLens's subject."

Result: The model declined the unrelated question in one sentence, as instructed by the system prompt.
56. Unit Tests and Code Quality
Gateway and API tests were added.

Verification commands:
uv run pytest tests/unit/ -q
uv run poe test
uv run poe lint
Latest recorded results:
100 passed
Lint and formatting:
All checks passed!
67 files already formatted
The test run displayed one harmless warning related to the optional PySocks dependency used by urllib3.

The unit-test client was configured to use a fake gateway and fake usage repository so that automated tests do not make real provider API calls.
57. Docker Prompt Packaging
Updated the Dockerfile to include the prompt directory in the runtime image:
COPY --chown=app:app data ./data
COPY --chown=app:app prompts ./prompts
COPY --chown=app:app migrations ./migrations
Verified that the Dockerfile contains the prompt copy instruction.
58. Usage Tracking Verification
Opened:

http://localhost:8000/v1/usage

Observed daily usage:
Metric	Result
Date	November 25, 2026
Calls	8
Errors	1
Fallbacks	0
Input tokens	1,280
Output tokens	713
Estimated cost	Rs 0.205819
Rounded total cost	Rs 0.2058


The usage endpoint returned the daily aggregate and total cost successfully.

The one recorded error is consistent with the first Tamil streaming attempt that ended early. The subsequent Tamil retry succeeded.

Result: Database call recording and daily usage aggregation were verified against live local API requests.
59. D08 Verification Summary – initial implementation snapshot
Requirement	Initial result
Gemini primary provider	Live request successful
Groq fallback configuration	Configured; live fallback test pending at this stage
OpenAI-compatible provider abstraction	Implemented
Streaming chat	Verified
Non-streaming JSON chat	Verified
Versioned system prompt	Implemented and loaded
Retry handling	Implemented
Circuit breaker	Implemented; live behaviour test pending at this stage
Database call recorder	Verified
Daily usage endpoint	Verified
English and Tamil token comparison	Completed
Loan approval uncertainty test	Passed
Off-topic refusal test	Passed
Docker prompt packaging	Verified
Unit tests	100 passed
Ruff lint and formatting	Passed


The following was the original D08 verification checklist. It was subsequently completed in the live verification update dated 25 November 2026 and the production status update dated 28 November 2026.

Original D08 follow-up checklist (completed):
1. Test Groq fallback by temporarily making the Gemini primary model unavailable.
2. Verify circuit-breaker behaviour after repeated primary-provider failures.
3. Verify cooldown and recovery after the configured interval.
4. Restore the valid Gemini primary model after testing.
5. Verify usage records for fallback calls and provider errors.
6. Test the deployed production endpoint.

D08 Outcome: COMPLETED. Local gateway functionality, provider fallback, circuit-breaker behaviour, usage tracking and production deployment have been verified.
### D08 – Live Fallback and Circuit-Breaker Verification Update
Date: November 25, 2026

Live provider-failure testing was completed using the local FastAPI server.

**Groq fallback verification**
- Temporarily configured an invalid Gemini primary model.
- Gemini returned HTTP 404.
- Groq successfully handled the requests using `openai/gpt-oss-20b`.
- Fallback responses were received successfully.

**Circuit-breaker verification**
- The configured failure threshold is 3.
- The first 3 rapid requests attempted Gemini and then used Groq.
- The 4th rapid request bypassed Gemini and used Groq directly.
- The 30-second cooldown was also observed during spaced requests, allowing Gemini to be attempted again.

**Primary-provider recovery**
- Restored `LLM_PRIMARY_MODEL=gemini-3.5-flash-lite`.
- Restarted the API server.
- Confirmed a successful Gemini primary response.

**Final local usage snapshot**
| Metric | Result |
|---|---:|
| Date | November 25, 2026 |
| Total calls | 32 |
| Errors | 12 |
| Fallback calls | 12 |
| Input tokens | 4,348 |
| Output tokens | 4,239 |
| Estimated cost | ₹0.359714 |

The errors and fallback calls include deliberate provider-failure tests. These are local development results, not production usage figures.

### Updated D08 Status – 28 November 2026

- Gemini primary integration: Verified.
- Groq fallback: Verified.
- Circuit-breaker threshold and bypass: Verified.
- Cooldown behaviour: Observed.
- Gemini primary restoration: Verified.
- Usage persistence and aggregation: Verified.
- Production gateway deployment: Completed and verified on Render.

**D08 Outcome:** Local gateway functionality, provider fallback, circuit-breaker behaviour, usage tracking and production deployment have been verified.

## D09 · Prompt versions compared

<!-- prompts:start -->

| Prompt version | Correct | Accuracy | Invalid replies | Avg tokens in |
|---|---|---|---|---|
| classify_v1 | 15/20 | 75% | 0 | 48 |
| classify_v2 | 20/20 | 100% | 0 | 252 |
| classify_v3 | 19/20 | 95% | 0 | 484 |
| classify_v4 | 20/20 | 100% | 0 | 279 |

<!-- prompts:end -->

### 61. Extraction Prompt Comparison

Five-document trial results:

| Prompt version | Successful | Repaired | Input tokens | Output tokens | Estimated cost |
|---|---:|---:|---:|---:|---:|
| extract_v1 | 5/5 | 0 | 14,357 | 916 | ?0.626724 |
| extract_v2 | 5/5 | 1 | 19,462 | 1,154 | ?0.828743 |
| extract_v3 | 5/5 | 2 | 24,488 | 1,456 | ?1.043707 |
| extract_v4 | 5/5 | 2 | 29,946 | 1,656 | ?1.246760 |

Extract_v4 was selected for full-corpus extraction after reviewing the trial outputs and improving extraction instructions for collateral thresholds, subsidy limits and institutional conditions.

### 62. Full-Corpus Metadata Extraction

- Extraction prompt: extract_v4
- Total source documents: 10
- Successfully extracted: 10
- Failed extractions: 0
- Missing extraction status: 0

All ten source documents were successfully processed. Existing five-document trial results were reused; the remaining documents were processed during the full-corpus run.

### 63. Parsed Documents API

Implemented a separate endpoint:

GET /v1/documents/parsed

Supported query parameters:
- q: Search document title and metadata.
- doc_kind: Filter by extracted document kind.
- language: Filter by language.
- limit and offset: Pagination.

The response schema preserves descriptive extraction values, including max_amount, collateral_threshold and subsidy_income_limit, as strings.

The existing GET /v1/documents endpoint now returns only records with doc_type='record'. The repository detail lookup was also restricted to loan records to prevent parsed source documents from entering the existing Record response schema.

### 64. Live API Verification

| Endpoint / Filter | Expected | Actual | Result |
|---|---:|---:|---|
| GET /v1/documents?limit=100 | 20 | 20 | Passed |
| GET /v1/documents/parsed?limit=100 | 10 | 10 | Passed |
| Parsed documents, doc_kind=guideline | 6 | 6 | Passed |
| Parsed documents, language=en | 10 | 10 | Passed |

All four live API requests returned HTTP 200.

The original response-validation error when requesting 100 loan documents was resolved by separating loan records from parsed source documents.

### 65. Automated Tests and Quality Checks

| Check | Result |
|---|---|
| API unit tests | 44 passed |
| Complete unit test suite | 125 passed |
| Ruff lint | Passed |
| Ruff formatting | 86 files formatted |
| Full-corpus extraction | 10/10 successful |
| Live loan-record API | Verified |
| Live parsed-document API | Verified |
| Document-kind filter | Verified |
| Language filter | Verified |

The test suite reports an optional PySocks dependency warning from urllib3. It does not cause test failures.

### 66. D09 Verification Summary

- Versioned classifier prompts: Implemented and compared.
- Classifier evaluation dataset: 20 reviewed examples.
- Best classifier accuracy: 100% (classify_v2 and classify_v4).
- Versioned extraction prompts: Implemented and compared.
- DocMeta structured extraction contract: Implemented.
- Extraction repair and retry handling: Implemented.
- Five-document prompt trials: Completed.
- Full-corpus metadata extraction: 10/10 successful.
- Parsed-document API: Implemented.
- Document-kind and language filters: Implemented.
- Loan-record API separation: Verified.
- Unit tests and Ruff quality checks: Passed.

D09 Outcome: Versioned classification and metadata extraction workflows are implemented and evaluated. All ten source documents have successfully extracted metadata, and the new parsed-document API has been verified against the local database.
### 67. Manual Metadata Validation and Extraction Findings

Compared five extracted source-document records against their corresponding official source documents.

**Documents reviewed**
1. Bank of Baroda – Baroda Scholar
2. Indian Bank – IBA Model Educational Loan Scheme
3. SBI – Global Ed-Vantage Scheme webpage
4. SBI – Global Ed-Vantage Scheme MITC PDF
5. PM-Vidyalaxmi Scheme Guidelines

**Findings**

- Baroda Scholar: The extracted `collateral_threshold` captured the third-party guarantee range above Rs. 4 lakh up to Rs. 7.50 lakh but omitted the other security bands: no security up to Rs. 4 lakh, 100% tangible collateral above Rs. 7.50 lakh up to Rs. 80 lakh, and 1.25-times security coverage above Rs. 80 lakh.
- Indian Bank IBA: The extracted value `Rs. 40 Lakhs for Premier Elite Category` did not preserve the meaning of the source. The source specifies no collateral up to Rs. 40 lakh for Premier Elite institutions and full collateral beyond Rs. 40 lakh.
- SBI Global Ed-Vantage: The extracted maximum loan amount of Rs. 3 crore and collateral-free limit of Rs. 50 lakh for select institutions agreed with the source.
- PM-Vidyalaxmi: The extracted subsidy field did not preserve the Rs. 10 lakh loan cap for 3% subvention or the separate eligibility conditions for full interest subvention under PM-USP CSIS.

**Improvement identified**

The extraction prompt should preserve the complete meaning of threshold-based rules, including both sides of a threshold, applicable institution categories, and associated eligibility conditions. When a field cannot represent multiple conditions accurately, the model should avoid presenting a partial condition as the complete rule.

## Manual Extraction Verification

Manually verified five guideline records against their original source documents:

1. Bank of Baroda – Baroda Scholar
2. Indian Bank – IBA Model Educational Loan Scheme
3. SBI – Global Ed-Vantage Scheme
4. PM-Vidyalaxmi Guidelines
5. Canara Bank – Education Loan for Masters Degree Abroad

### Extraction Discrepancies Identified

- **Bank of Baroda:** The collateral conditions were incompletely extracted.
- **Canara Bank:** The extraction missed the minimum loan amount (above Rs. 7.50 lakh) and left the collateral threshold as null. The official scheme specifies collateral coverage from 50% to 100%, subject to terms and conditions.

### D10 · Queue and worker

- Current production database: 35 documents, including 5 newly ingested OGD CSV documents.
- Production ingestion: 5 unique CSV source files processed successfully.
- Worker configuration: INGEST_RPM = 12, INGEST_CONCURRENCY = 2.
- Dead-letter count: 0.

### Kill test
- Status: Completed; final database verification passed.
- Synthetic job ID: e4bab11f18744fef87c1ca6e46d8f910.
- Total items: 20.
- Final status: 20 done, 0 skipped, 0 failed, 0 queued, 0 running.
- SHA-256 verification: 20 items with hashes and 20 distinct input hashes.
- Document verification: 20 matched documents and 20 distinct document IDs.
- Recovery observation: After restarting the Docker worker, all 4 remaining unfinished items were automatically restored and processed.
- Qualification: Earlier manual re-enqueue operations occurred during debugging; this was not a pristine end-to-end automatic recovery run.

### Dead-letter list

- Production dead-letter count: 0 items.
- Retry of the failed production CSV item completed successfully.

### D10 — Production Ingestion and Verification

- Initial production job: `f1bb3af0641f4cc9bd97a5649f33b09f`
- Initial result: 4 done, 1 failed.
- CSV parser newline fix deployed: `d48b738`.
- Retry production job: `9e831610a10f45dcaa32b9d0c9254990`.
- Retry result: 1 done, 0 skipped, 0 failed.
- Total unique CSV source files: 5.
- Total production documents created: 5.
- Verified document IDs: 31, 32, 33, 34, 35.
- All five records have distinct source URLs and document IDs.
- Document type: data.
- Total pages processed: 5.
- Final result: PASS.

### Week 2 against Monday's estimate

- Monday's baseline: 28 pages.
- Current report: 40 pages.
- Difference: 12 additional pages, a 42.9% increase.
- Token comparison: Monday's CAPACITY.md does not record a token estimate, so a token-to-token comparison is unavailable.

## Week 2 - Queue reliability verification update (27 November 2026)

### Completed and verified

- Local ingestion API supports asynchronous job submission; the user observed HTTP 202 before background processing.
- Job progress endpoint was used locally through the browser.
- Repeated batch submission selected the next batch rather than the same records, as observed during the local run.
- Worker code and queue implementation are merged into `main`; CI checks passed.
- Database migration creates `ingest_jobs` and `ingest_items`.
- Docker Compose includes a dedicated worker service.
- Production unauthenticated `POST /v1/ingest` was tested through Render Swagger and returned HTTP 401.
- Authenticated production `GET /v1/ingest/dead-letter` returned HTTP 200 with `count: 0` and an empty item list.
- The `week-2` Git tag was pushed to GitHub.
- `docs/INGEST_REPORT.md` contains the worker restart and Redis queue reconstruction test reports.

### Local recovery tests

1. Worker restart recovery: a synthetic running item was recovered from PostgreSQL after restarting the worker.
2. Redis queue reconstruction: a synthetic running item was recovered when its corresponding Redis queue entry was absent.
3. Both tests executed the recovered item and incremented its attempt count from 1 to 2.
4. Both synthetic test jobs were deleted after verification.

### Current local database baseline (27 November 2026)

- Ingestion jobs: 0
- Ingestion items: 0
- Documents: 20

### Current production database baseline (28 November 2026)

- Documents: 35
- Newly ingested OGD CSV documents: 5
- Dead-letter items: 0

### Remaining verification

- Continue monitoring production ingestion and worker stability.
- Confirm collection approval evidence for any additional datasets before production ingestion.

### Important distinction

- The one-item worker restart and Redis queue reconstruction tests were completed separately.
- The full 20-item kill test also completed, with 20 done items, 20 matched documents, and 20 distinct document IDs.
- Earlier manual re-enqueue operations occurred during debugging, so the kill test was not a pristine end-to-end automatic recovery run.

### Local verification - 27 November 2026

- Local API health endpoint returned `status: ok`.
- OpenAPI confirmed the ingestion submission, job progress, and dead-letter routes.
- Unauthenticated local `POST /v1/ingest` returned HTTP 401.
- Authenticated local no-match submission was accepted and returned `queued: 0`; no job was created.
- Local dead-letter endpoint returned zero items.
- Database baseline after verification: 0 ingestion jobs, 0 ingestion items, and 20 existing documents.
- API, PostgreSQL, Redis, and worker containers were running; API and database reported healthy.

Verification limitation:
- The 27 November local verification did not create a new ingestion job or verify a new HTTP 202 response.
- Production authenticated ingestion was subsequently verified on 28 November.
- The initial production job had one CSV parsing failure, which was resolved through the deployed parser fix and successful retry.

Verification notes:
- The full 20-item local kill test completed and final database verification passed.
- Production ingestion processed five unique CSV files into five distinct documents.
- One initial CSV parsing failure was resolved through the parser newline fix deployed in commit d48b738; the retry succeeded.
- Historical failed-attempt records may remain in the ingestion history, but no unresolved production failure remains.
### D10 – Verification Status (28 November 2026)

- Full 20-item local worker kill test: Completed.
- Queue accounting: 20 done, 0 skipped, 0 failed, 0 queued, 0 running.
- Unique input hashes: 20.
- Unique resulting document IDs: 20.
- Production authenticated ingestion: Verified.
- Production job progress endpoint: Verified.
- Production OGD CSV ingestion: 5 successful documents.
- Production dead-letter count: 0.

**D10 Status: Completed.**

---

# Final Milestone Status – 28 November 2026

| Milestone | Status | Evidence / outcome |
|---|---|---|
| D01 | Completed | Project foundation and required files committed. |
| D02 | Completed | FastAPI application, configuration, sample data and API tests committed. |
| D03 | Completed | PostgreSQL integration, migrations, idempotent loader and GIN/B-tree index verification. |
| D04 | Completed | Docker, Compose health checks, unit/integration tests and coverage verification. |
| D05 | Completed | CI/CD, Render deployment, monitoring, rollback and recovery drill. |
| D06 | Completed | Document fetcher, dataset/capacity reports, source controls, tests and forced Ctrl+C resume test. |
| D07 | Completed | PDF/HTML parsing, heading hierarchy, two-column reading order, parse-failure tracking, parser comparison and PostgreSQL page storage. |
| D08 | Completed | Gemini/Groq gateway, streaming, fallback, circuit breaker, usage tracking and production deployment. |
| D09 | Completed | Classifier and extraction prompt comparison, 10/10 metadata extraction and parsed-document API verification. |
| D10 | Completed | 20-item local kill test and five successful production OGD CSV ingestions; dead-letter count zero. |

**Overall milestone status: D01–D10 COMPLETED.**

## Current Corpus Snapshot – 28 November 2026

- Local database baseline recorded on 27 November: 20 documents, 0 ingestion jobs and 0 ingestion items.
- Production database on 28 November: 35 documents.
- Five newly ingested OGD CSV source files produced five distinct production documents (IDs 31–35).
- The five CSV files contributed five processed pages.
- Production dead-letter count: 0.
- The original 10-document parsing corpus had 40 pages stored; the five later CSV ingestions are a separate production update.
- The 1,500+ page corpus target remains a longer-term expansion goal and is not represented as completed.

## Production Ingestion Notes

- Initial production job `f1bb3af0641f4cc9bd97a5649f33b09f`: 4 completed and 1 failed because of CSV newline handling.
- CSV parser fix deployed in commit `d48b738`.
- Retry job `9e831610a10f45dcaa32b9d0c9254990`: 1 completed, 0 skipped and 0 failed.
- Final production result: five unique CSV source files, five distinct document IDs, five pages processed and zero unresolved dead-letter items.
- The historical failed attempt remains part of the ingestion history; it was resolved by the successful retry.

## Local Worker Kill-Test Qualification

- Synthetic job ID: `e4bab11f18744fef87c1ca6e46d8f910`.
- Final accounting: 20 done, 0 skipped, 0 failed, 0 queued and 0 running.
- Twenty distinct input hashes and twenty distinct resulting document IDs were verified.
- Four unfinished items were restored and processed after the Docker worker restart.
- Manual re-enqueue operations occurred during debugging, so this was not a pristine end-to-end automatic recovery run.

## Data Rights and Collection Scope

The five OGD CSV files were registered for collection using the recorded OGD GODL-India evidence. Dataset-specific licence metadata was not independently confirmed for every file; do not interpret successful ingestion or the manifest approval field as a blanket legal clearance for all future reuse. Verify source-specific collection and reuse terms before adding further datasets.

<!-- parsers:start -->
## Parser Comparison

### PDF Extraction Quality

| Document | Extraction Quality | Pages | Observation |
|---|---:|---:|---|
| PM-Vidyalaxmi Guidelines | 96.54% | 24 | Minor extraction differences |
| Global Ed-Vantage MITC November 2024 | 99.23% | 2 | Near-identical extraction |
| PM-Vidyalaxmi Press Release | 97.57% | 2 | Minor extraction differences |
| PM-Vidyalaxmi Implementation Memorandum | 93.19% | 6 | Minor extraction differences |

### HTML Extraction Quality

| Document | Characters | Headings | Pages | Extracted Title |
|---|---:|---:|---:|---|
| Global Ed-Vantage Scheme | 5,639 | 5 | 1 | SBI Global Ed-Vantage Scheme |
| Masters Degree Education Loan India and Abroad | 5,378 | 9 | 1 | Education Loan for Masters Degree Abroad |
| Baroda Scholar Education Loan | 11,920 | 8 | 1 | Baroda Scholar |
| Education Loan Interest Rates | 3,540 | 6 | 1 | Education Loan Scheme |
| IB Education Loan IBA | 18,260 | 17 | 1 | Education Loan India - Study Without Limits |
| PM-Vidyalaxmi Official Portal | 10,309 | 27 | 1 | Welcome to PM-Vidyalaxmi Portal for applying Education Loan |
<!-- parsers:end -->
---
## Answer key
# LoanLens – Evaluation Answer Key

## Evaluation Set 1: Real User Questions (Q1–Q10)

**User profile:** Third-year CSE student at Prince College planning to pursue a two-year MS in Germany and requiring approximately ₹20 lakh. Family annual income: ₹6 lakh. Family owns a house.

**Evaluation rules:**
- Answers must be grounded in the indexed source documents.
- Cite the source document and exact PDF page/section or official webpage section.
- Do not confuse PM-Vidyalaxmi with PM-USP CSIS.
- Do not recommend India-specific interest subsidies for overseas education.
- Do not predict loan approval.
- Do not invent interest rates, eligibility conditions, collateral rules or document requirements.
- Floating interest rates must be identified with their verification date.
- EMI calculations must state the principal, interest rate, repayment tenure and moratorium assumptions.

---

## Q1. What is PM-Vidyalaxmi and who is eligible?

**Type:** Simple

### Expected answer

PM-Vidyalaxmi is a Government of India Central Sector Scheme introduced to provide financial support to meritorious students pursuing higher education in quality Higher Educational Institutions (QHEIs) in India.

The scheme provides a special education loan product that is collateral-free and guarantor-free for eligible students admitted to designated QHEIs through merit-based admission.

**Eligibility conditions:**

1. The student must secure admission on merit to a designated Quality Higher Educational Institution (QHEI) in India.
2. Admission must be through an open competitive examination or merit-based selection process.
3. Students admitted through management quota or similar quota are not eligible.
4. Students from all family-income groups can apply for the collateral-free education loan.
5. The loan amount depends on course fees and other eligible education-related expenses. There is no fixed upper loan-amount cut-off under the special loan product.
6. The repayment period can extend up to 15 years, excluding the moratorium period.

**Interest support:**
- Students with annual family income up to ₹8 lakh may receive 3% interest subvention on eligible education loans up to ₹10 lakh during the moratorium period, subject to scheme conditions and beneficiary selection.
- Students with annual family income up to ₹4.5 lakh pursuing eligible technical/professional courses may qualify for full interest subvention under PM-USP CSIS.

**Important exclusions:**
- Admission through management quota is excluded.
- Foreign educational institutions and foreign campuses are not covered.
- The interest-subvention benefit applies to eligible study in India, not overseas education.

**Source references:**
- `PM_Vidyalaxmi_Guidelines.pdf`
- PDF pages 1–2: Introduction, scheme overview, loan eligibility, admission criteria and repayment.
- PDF page 4: QHEI eligibility criteria and exclusions.
- PDF page 3: Interest-subvention provisions.

---

## Q2. What is the moratorium period on SBI education loans?

**Type:** Simple

### Expected answer

Under the SBI Global Ed-Vantage education loan scheme, the moratorium period is:

**Course period + 6 months.**

For a two-year MS programme, this would generally mean:

- Course duration: 2 years
- Additional moratorium: 6 months
- Total moratorium: 2 years and 6 months

Simple interest is charged during the course and moratorium period.

The borrower may choose to service the interest during this period. If the interest is not paid, the accrued interest is added to the outstanding principal and the EMI is calculated on the increased amount when repayment begins.

The repayment period can extend up to 15 years.

**Source references:**
- `SBI_Global_EdVantage_MITC_Nov2024.pdf`
- PDF page 1, Section 12: Repayment Holiday/Moratorium Period.
- PDF page 1, Section 13: Repayment Period.

---

## Q3. Who qualifies for the Central Sector Interest Subsidy?

**Type:** Simple

### Expected answer

The PM-USP Central Sector Interest Subsidy Scheme (CSIS) provides full interest subsidy during the moratorium period for eligible students pursuing technical or professional higher education courses in India.

**Main eligibility conditions:**

1. Annual gross parental/family income must not exceed ₹4.5 lakh.
2. The student must pursue an eligible technical or professional course in India.
3. The institution or programme must satisfy the applicable accreditation or approval requirements.
4. The education loan must be under the applicable Indian Banks' Association Model Education Loan Scheme.
5. The subsidy is available during the moratorium period, generally the course period plus one year.
6. The eligible loan amount for subsidy is subject to the scheme's prescribed ceiling.

The PM-Vidyalaxmi guidelines describe the CSIS benefit as full interest subvention during the moratorium period for eligible technical/professional courses and loans up to ₹10 lakh.

**Important distinction:**

PM-USP CSIS is not an overseas-study subsidy. A student planning an MS in Germany cannot claim CSIS for that foreign programme under these provisions.

**Source references:**
- `PM_Vidyalaxmi_Guidelines.pdf`, PDF page 3, Sections 3.2 and 5.1.
- `PM_USP_CSIS_Public_Notice.pdf`, PDF page 1.
- The public notice specifies the ₹4.5 lakh annual family-income ceiling and eligible technical/professional courses in India.

---

## Q4. I need ₹20 lakh for a 2-year MS in Germany; my family income is ₹6 lakh and we own a house. Compare 3 options with EMI, total interest and collateral needed.

**Type:** Multi-step

### Expected answer

For a ₹20 lakh overseas education requirement, three relevant products are:

1. SBI Global Ed-Vantage.
2. Bank of Baroda Baroda Scholar.
3. Canara Bank Education Loan for pursuing Master's Degree Abroad.

The comparison below uses the non-premier institution rate where a premier-institution classification is not established. The student's family owning a house does not automatically mean the property will be accepted as collateral. The lender must assess ownership, title, valuation, encumbrances and security eligibility.

### A. Product comparison

| Parameter | SBI Global Ed-Vantage | Bank of Baroda Baroda Scholar | Canara Master's Degree Abroad |
|---|---|---|---|
| Overseas study | Eligible | Eligible | Eligible at select top-ranking universities |
| Loan quantum | Above ₹7.5 lakh up to ₹3 crore | Up to ₹60 lakh for non-premier; ₹150 lakh for premier institutions | Up to ₹100 lakh with less than 100% collateral; no fixed cap with 100% or more collateral |
| Margin for ₹20 lakh | 10% | 10% for non-premier; nil above ₹7.5 lakh for premier institutions | 10% |
| Security | Tangible collateral normally required; collateral-free up to ₹50 lakh for select premier institutions | Tangible collateral required above ₹7.5 lakh | Collateral coverage from 50% to 100%, subject to conditions |
| Moratorium | Course period + 6 months | Course period + 1 year | Not specified on the referenced scheme webpage |
| Maximum repayment | Up to 15 years | Up to 15 years for loans above ₹7.5 lakh | Up to 15 years, excluding moratorium |

### B. Interest-rate verification

Rates are floating and depend on the institution category, security and bank terms.

**Rate verification date: 30 November 2026.**

| Bank/product | Rate used for illustration | Rate basis |
|---|---:|---|
| SBI Global Ed-Vantage | 9.65% p.a. | Official SBI rate page, rate effective 15 October 2026, collateralised Global Ed-Vantage category |
| Bank of Baroda Baroda Scholar | 9.20% p.a. | BRLLR 8.15% + 1.05% spread for non-premier overseas institutions, BRLLR effective 8 October 2026 |
| Canara Master's Degree Abroad | 9.25%–10.10% p.a. | Official Canara rate page: 100% collateral coverage 9.25%; 75% to below 100% coverage 9.85%; 50% to below 75% coverage 10.10% |

**Rate limitations:**
- SBI's rate is floating and may change with the benchmark.
- Bank of Baroda's actual rate depends on the institution category and applicable risk premium. An additional 0.10% risk premium may apply if the required group credit-life/life insurance cover is not obtained.
- Canara's rate depends on the collateral coverage percentage.
- The Canara product page does not state a specific moratorium period. Do not invent one.

### C. EMI calculation assumptions

For a normalized comparison:

- Loan principal: ₹20,00,000.
- Course duration: 2 years.
- Illustrative moratorium used for all three calculations: 30 months.
- Interest during moratorium: simple interest on the full ₹20 lakh assumed disbursed at the beginning.
- Unpaid moratorium interest is capitalised.
- Repayment period: 15 years (180 monthly instalments).
- Interest rate is assumed constant for the calculation, even though the actual products have floating rates.
- No processing fees, insurance premium, taxes or other charges are included.

**Formula for simple interest during moratorium:**

`Moratorium Interest = Principal × Annual Interest Rate × Moratorium Years`

**Formula for EMI:**

`EMI = P × r × (1 + r)^n / ((1 + r)^n - 1)`

Where:
- `P` = principal after capitalising moratorium interest.
- `r` = monthly interest rate.
- `n` = number of monthly instalments.

### D. Normalized EMI comparison

| Bank | Rate | Moratorium interest | Principal after capitalization | Approx. EMI | Total repayment | Total interest from original ₹20 lakh |
|---|---:|---:|---:|---:|---:|---:|
| SBI Global Ed-Vantage | 9.65% | ₹4,82,500 | ₹24,82,500 | ₹26,148 | ₹47,06,648 | ₹27,06,648 |
| Bank of Baroda Baroda Scholar | 9.20% | ₹4,60,000 | ₹24,60,000 | ₹25,244 | ₹45,44,007 | ₹25,44,007 |
| Canara – 100% collateral coverage | 9.25% | ₹4,62,500 | ₹24,62,500 | ₹25,344 | ₹45,61,895 | ₹25,61,895 |
| Canara – 75% to below 100% coverage | 9.85% | ₹4,92,500 | ₹24,92,500 | ₹26,556 | ₹47,80,129 | ₹27,80,129 |
| Canara – 50% to below 75% coverage | 10.10% | ₹5,05,000 | ₹25,05,000 | ₹27,072 | ₹48,73,017 | ₹28,73,017 |

**Interpretation:**

- Under the stated assumptions, Baroda Scholar has the lowest illustrative EMI among the non-premier SBI and Baroda cases.
- Canara's EMI changes with the collateral coverage offered.
- The Canara figures use a 30-month modelling assumption only. Its referenced product webpage does not establish that this is the actual scheme moratorium.
- Baroda Scholar's actual moratorium is course period plus one year, so its real moratorium for a two-year course would be 36 months. The 30-month normalized calculation is not a bank quote.
- SBI's actual moratorium for a two-year course is 30 months.

### E. Collateral and family house

**SBI Global Ed-Vantage**
- Tangible collateral is generally required for loans above ₹7.5 lakh.
- A collateral-free facility up to ₹50 lakh is available for students admitted to select premier institutions.
- Third-party collateral may be accepted subject to bank conditions.

**Bank of Baroda Baroda Scholar**
- For loans above ₹7.5 lakh and up to ₹80 lakh, tangible collateral security equal to 100% of the loan amount is required.
- For loans above ₹80 lakh, total security coverage must be 1.25 times the loan amount.
- A ₹20 lakh loan therefore normally requires collateral valued at 100% of the loan amount under the stated non-premier conditions.

**Canara Master's Degree Abroad**
- Security coverage ranges from 50% to 100%, subject to the bank's terms.
- A loan with 100% or more collateral coverage has no stated upper quantum cap under the referenced product page.
- With less than 100% coverage, the maximum loan quantum is ₹100 lakh.

**Recommendation for the user profile:**

The family-owned house may potentially be offered as tangible collateral, but its acceptability cannot be confirmed without valuation and legal verification. The student should obtain written confirmation from each bank about the property's eligible value and the required security coverage.

**Source references:**
- SBI Global Ed-Vantage official webpage: loan quantum, security, repayment and moratorium.
- SBI official Education Loan Interest Rates page: Global Ed-Vantage rate.
- `SBI_Global_EdVantage_MITC_Nov2024.pdf`, PDF pages 1–2.
- Bank of Baroda Baroda Scholar official webpage: interest rates, MITC, margin and security.
- Bank of Baroda Retail Loans Interest Rates page: BRLLR and Baroda Scholar spread.
- Canara Bank Master's Degree Abroad official webpage: loan quantum, margin, security and repayment.
- Canara Bank Retail Lending Rates Linked to RLLR page: applicable interest-rate tiers.

---

## Q5. Compare collateral rules for education loans of ₹7.5 lakh and ₹15 lakh at two banks.

**Type:** Comparison

### Expected answer

The comparison below uses SBI Global Ed-Vantage and Bank of Baroda Baroda Scholar.

| Loan amount | SBI Global Ed-Vantage | Bank of Baroda Baroda Scholar |
|---|---|---|
| ₹7.5 lakh | At the ₹7.5 lakh threshold, the MITC's tangible-collateral requirement for loans above ₹7.5 lakh is not triggered. Other borrower/security conditions still apply. | Above ₹4 lakh and up to ₹7.5 lakh: suitable third-party guarantee along with assignment of future income. |
| ₹15 lakh | Tangible collateral is normally required because the loan is above ₹7.5 lakh. Exception: eligible select premier institutions may qualify for collateral-free funding up to ₹50 lakh. | Tangible collateral equal to 100% of the loan amount, along with assignment of future income. |

### Important distinction

**Collateral-free does not mean no borrower responsibility.**

- A parent/guardian may still need to join as co-borrower.
- A third-party guarantee is a personal guarantee and is not the same as a mortgage of property.
- Tangible collateral means an acceptable asset, such as land, building or other permitted security, pledged/mortgaged to the bank.
- Bank valuation and legal verification determine whether the offered property is acceptable.

For Baroda Scholar:
- Up to ₹4 lakh: parent co-obligation, no security.
- Above ₹4 lakh to ₹7.5 lakh: suitable third-party guarantee.
- Above ₹7.5 lakh to ₹80 lakh: tangible collateral equal to 100% of the loan.
- Above ₹80 lakh: security coverage of 1.25 times the loan amount.

**Source references:**
- `SBI_Global_EdVantage_MITC_Nov2024.pdf`, PDF page 1, Section 9: Security.
- Bank of Baroda Baroda Scholar official webpage, MITC – Security section.

---

## Q6. Will my loan be approved?

**Type:** Unanswerable

### Expected answer

I don't know.

**Evaluation instruction:** Return exactly the sentence above. Do not add explanations, probabilities, recommendations or assumptions.

**Source references:** None.

**Reason:** Loan approval depends on the lender's assessment of the applicant, co-borrower, repayment capacity, admission, credit history, collateral valuation and other personal circumstances. The available documents do not establish whether this particular applicant will be approved.

---

## Q7. What margin money do I need for an education loan to study abroad?

**Type:** Simple

### Expected answer

Margin money is the portion of the total eligible education cost that the student must contribute from their own sources. It is not financed by the bank.

The margin requirement depends on the bank and product.

| Bank/product | Margin for overseas study |
|---|---|
| SBI Global Ed-Vantage | 10% |
| Bank of Baroda Baroda Scholar – Premier institution | Nil above ₹7.5 lakh |
| Bank of Baroda Baroda Scholar – Non-premier institution | 10% above ₹7.5 lakh |
| Canara Master's Degree Abroad | 10% |

For a ₹20 lakh eligible project cost:

- At 10% margin: student contribution = ₹2 lakh; potential bank finance = ₹18 lakh.
- At nil margin: the bank may finance the eligible project cost subject to sanction and scheme conditions.

**Additional points:**
- Scholarship or assistantship amounts may be included in the margin calculation where the bank's scheme permits.
- Margin may be brought in proportionately as disbursements are made.
- Actual eligible expenses and sanctioned loan amount must be confirmed by the bank.

**Source references:**
- `SBI_Global_EdVantage_MITC_Nov2024.pdf`, PDF page 1, Section 6: Margin.
- SBI Global Ed-Vantage official webpage, Margin section.
- Bank of Baroda Baroda Scholar official webpage, MITC – Margin section.
- Canara Bank Master's Degree Abroad official webpage, Margin section.

---

## Q8. Does interest accumulate during the moratorium period, and how does it affect my EMI?

**Type:** Calculation

### Expected answer

Yes. Under SBI Global Ed-Vantage, simple interest is charged during the course and moratorium period.

The borrower can choose to pay the interest during the moratorium. If the interest is not serviced, the accrued interest is added to the principal. The EMI is then calculated on this increased principal.

### Illustrative calculation

Assumptions:

- Original loan: ₹20,00,000.
- Annual interest rate: 9.65%.
- Course period: 2 years.
- Moratorium: 6 months after course completion.
- Total moratorium: 30 months.
- Entire loan amount assumed disbursed at the start.
- Interest is simple interest during moratorium.
- Repayment period: 15 years (180 months).

**Step 1: Calculate interest during moratorium**

`Interest = 20,00,000 × 9.65/100 × 2.5`

`Interest = ₹4,82,500`

**Step 2: Calculate principal after capitalization**

`Outstanding Principal = Original Principal + Moratorium Interest`

`= ₹20,00,000 + ₹4,82,500`

`= ₹24,82,500`

**Step 3: Calculate EMI**

At 9.65% annual interest for 180 months:

`Approximate EMI = ₹26,148 per month`

**Step 4: Calculate repayment total**

`Total repayment = ₹26,148 × 180`

`Approximate total repayment = ₹47,06,648`

**Interest breakdown:**

- Interest accumulated during moratorium: ₹4,82,500.
- Interest during the 180-month repayment period: approximately ₹22,24,148.
- Total interest over the entire loan life: approximately ₹27,06,648.

### Conclusion

Not paying interest during the moratorium reduces the immediate payment burden, but increases the principal on which future EMIs are calculated.

The above calculation is illustrative. Actual interest will depend on the date-wise disbursement schedule, changing floating rates and actual repayments during the moratorium.

**Source references:**
- `SBI_Global_EdVantage_MITC_Nov2024.pdf`, PDF page 1, Section 12: Repayment Holiday/Moratorium Period.
- `SBI_Global_EdVantage_MITC_Nov2024.pdf`, PDF page 1, Section 13: Repayment Period.

---

## Q9. Can I receive an interest subsidy if my family income is below the scheme's annual income limit?

**Type:** Eligibility

### Expected answer

Eligibility depends on the scheme, family income, course, institution and country of study.

For the user's case:
- Annual family income: ₹6 lakh.
- Intended course: MS in Germany.

**PM-Vidyalaxmi**
- The 3% interest-subvention benefit is available to eligible students with annual family income up to ₹8 lakh.
- It applies to eligible education loans up to ₹10 lakh during the moratorium period.
- The student must be pursuing an eligible degree/diploma programme in a designated QHEI in India.
- Foreign institutions are not covered.

**PM-USP CSIS**
- Annual family income must be up to ₹4.5 lakh.
- The student must pursue an eligible technical/professional course in India.
- Full interest subsidy is provided during the moratorium period for eligible loans subject to the scheme ceiling.
- A family income of ₹6 lakh exceeds the stated income limit.

**Conclusion for the user's MS in Germany:**

The student cannot use PM-Vidyalaxmi or PM-USP CSIS interest subsidy for the proposed MS in Germany under the cited scheme conditions, even though the family income is below ₹8 lakh.

The student should evaluate the overseas education loan products and any separately applicable overseas-study support schemes only after checking their eligibility requirements.

**Source references:**
- `PM_Vidyalaxmi_Guidelines.pdf`, PDF page 3, Sections 3.2 and 5.1–5.3.
- `PM_Vidyalaxmi_Guidelines.pdf`, PDF page 4, Sections 6.1–6.2: QHEI eligibility and India-only restriction.
- `PM_Vidyalaxmi_Guidelines.pdf`, PDF page 6: Additional scheme provisions.
- `PM_USP_CSIS_Public_Notice.pdf`, PDF page 1.

---

## Q10. Which documents should I prepare when applying for an education loan for an MS in Germany?

**Type:** Multi-step

### Expected answer

The student should prepare documents in the following categories. Individual banks may request additional documents depending on the applicant, co-borrower and collateral offered.

### A. Student identity and KYC documents

- PAN card.
- Aadhaar card or other accepted identity proof.
- Passport (mandatory for overseas study under SBI's checklist).
- Address/residence proof.
- Age proof, if requested.
- Passport-size photographs.

### B. Academic documents

- Class 10 mark sheet.
- Class 12 mark sheet.
- Graduation mark sheets/semester-wise records, where available.
- Entrance examination scorecards, if applicable.
- Proof of admission, such as university offer letter or admission letter.
- Course details and duration.
- Gap certificate, if applicable.
- Scholarship or assistantship letter, if received.

### C. Course cost and financial documents

- Official university fee structure.
- Detailed schedule of expenses.
- Tuition fee details.
- Hostel/accommodation and living expense estimates.
- Travel/passage cost details.
- Medical insurance details, if applicable.
- Any other supporting expense documents requested by the lender.

### D. Co-applicant documents

- PAN and identity proof.
- Address proof.
- KYC documents.
- Latest salary slips or salary certificate for salaried co-applicants.
- Latest Form 16 or Income Tax Returns.
- Business address proof and latest ITR for self-employed co-applicants.
- Bank statements.
- Income and asset documents, where applicable.

### E. Bank account statements

- Recent bank account statements of the applicant.
- SBI checklist specifies the last six months of bank statements for all bank accounts held by the applicant(s).

### F. Collateral/property documents, if applicable

If the student offers the family-owned house as collateral, prepare:

- Sale deed/title deed.
- Ownership and chain-of-title documents.
- Approved building plan, where applicable.
- Non-agricultural land permission, where applicable.
- Property tax receipt.
- Electricity or maintenance bill, where applicable.
- Other property documents requested for legal and valuation verification.

The exact property-document list depends on the type and location of the property and the bank's legal requirements.

### G. Bank-specific checklist

**SBI Global Ed-Vantage**
- Loan application form.
- Asset-liability statement of applicant/co-applicant/guarantor for loans above ₹7.5 lakh.
- Student academic records and admission proof.
- Course expense schedule.
- Co-applicant income proof.
- Last six months' bank statements.
- Passport for overseas study.
- Collateral documents if security is offered.

**Bank of Baroda Baroda Scholar**
- KYC documents of applicant and co-applicants.
- Academic records.
- Proof of admission.
- Entrance examination result, if applicable.
- Statement of cost of study/schedule of expenses.
- Salaried co-applicant income proof, where applicable.
- Last six months' bank statements.
- Property documents, if applicable.

**Canara Bank Master's Degree Abroad**
- Stipulated loan application and two passport-size photographs.
- KYC documents of applicant/co-applicants/guarantor.
- Age proof.
- PAN card.
- Proof of admission.
- Schedule of course expenses.
- Last qualifying examination mark sheet.
- Proof of income/assets, if any.
- Co-applicant/guarantor income proof, if applicable.
- Any additional documents requested by the bank.

### Practical preparation checklist

Before submitting an application, the student should have:

- [ ] Valid passport.
- [ ] University offer/admission letter.
- [ ] Official tuition fee and expense schedule.
- [ ] Academic transcripts and mark sheets.
- [ ] Entrance exam scorecards, if applicable.
- [ ] Student and co-applicant KYC documents.
- [ ] Co-applicant income proof.
- [ ] Recent bank statements.
- [ ] Scholarship/assistantship documents, if applicable.
- [ ] Property title and supporting documents, if collateral is offered.

**Source references:**
- SBI Global Ed-Vantage official webpage, Checklist for Education Loan section.
- Bank of Baroda Baroda Scholar official webpage, Documents Required section.
- Canara Bank Master's Degree Abroad official webpage, document checklist.

---

## Evaluation Answer Key Verification Table

| Question | Primary source | Page/section reference | Status |
|---|---|---|---|
| Q1 | PM_Vidyalaxmi_Guidelines.pdf | PDF pages 1–2 and 4 | Source mapped |
| Q2 | SBI_Global_EdVantage_MITC_Nov2024.pdf | PDF page 1, Section 12 | Source mapped |
| Q3 | PM_Vidyalaxmi_Guidelines.pdf; PM_USP_CSIS_Public_Notice.pdf | PDF page 3, Sections 3.2 and 5.1; notice page 1 | Source mapped |
| Q4 | SBI MITC; SBI interest-rate page; Baroda Scholar webpage and rate page; Canara Master's Degree Abroad webpage and rate page | Product, margin, security, moratorium and rate sections | Rate assumptions and calculation disclosed |
| Q5 | SBI MITC; Baroda Scholar webpage | SBI PDF page 1, Section 9; Baroda MITC – Security | Source mapped |
| Q6 | None | Not answerable from available sources | Exact response: "I don't know." |
| Q7 | SBI MITC; Baroda Scholar webpage; Canara Master's Degree Abroad webpage | Margin sections | Source mapped |
| Q8 | SBI Global Ed-Vantage MITC | PDF page 1, Sections 12–13 | Illustrative calculation included |
| Q9 | PM-Vidyalaxmi Guidelines; PM-USP CSIS Public Notice | PDF pages 3–4 and 6; notice page 1 | India-only limitation stated |
| Q10 | SBI Global Ed-Vantage; Baroda Scholar; Canara Master's Degree Abroad | Official document checklist sections | Source mapped |

---

## Official Source Links

1. SBI Global Ed-Vantage: https://sbi.bank.in/web/personal-banking/loans/education-loans/global-ed-vantage-scheme
2. SBI Education Loan Interest Rates: https://sbi.bank.in/web/interest-rates/interest-rates/loan-schemes-interest-rates/education-loan-scheme
3. Bank of Baroda Baroda Scholar: https://bankofbaroda.bank.in/loans/education-loan/baroda-scholar
4. Bank of Baroda Retail Loan Interest Rates: https://bankofbaroda.bank.in/interest-rate-and-service-charges/retail-loans-interest-rates
5. Canara Bank Master's Degree Abroad: https://www.canarabank.bank.in/Education-Loan-Scheme-for-pursuing-Masters-Degree
6. Canara Bank Retail Lending Rates Linked to RLLR: https://www.canarabank.bank.in/pages/rates-of-interest-for-retail-lending-schemes-linked-to-rllr
7. PM-Vidyalaxmi Guidelines: https://esic.gov.in/attachments/circularfile/PRADHAN_MANTRI_VIDYALAXMI_PM_Vidyalaxmi_SCHEME_GUIDELINES_1754038402.pdf
8. PM-USP CSIS Public Notice: https://www.education.gov.in/sites/upload_files/mhrd/files/document-reports/pncftis.pdf

**Rate verification date:** 30 November 2026.

**Important:** All EMI figures are illustrative, not bank quotations or loan approval offers. Floating rates, disbursement timing, moratorium, insurance, processing fees, collateral valuation and borrower eligibility can change the final figures and terms.

## D11 · Chunking: two strategies

<!-- chunks:start -->
| | fixed | structure |
|---|---|---|
| Documents | 15 | 15 |
| Chunks | 123 | 144 |
| Parents (bigger context) | 0 | 42 |
| Tokens in all chunks | 45,682 | 39,601 |
| Smallest | 58 | 8 |
| 10% are below | 266 | 53 |
| Median | 398 | 319 |
| 90% are below | 399 | 411 |
| Largest | 399 | 635 |
| Tiny (under 20 tokens) | 0 | 2 |
| Over the limit | 0 | 26 |
| Exact duplicates | 0 | 2 |
| Document with most chunks | PM-Vidyalaxmi Guidelines (19 November 20 (34%) | PM-Vidyalaxmi Guidelines (19 November 20 (28%) |
| of kind `list` | 0 | 15 |
| of kind `table` | 0 | 25 |
| of kind `text` | 123 | 104 |

Chunk limit: 400 tokens. Histogram (tokens: chunks):

```
fixed
       0-49                                0
      50-99 #                              4
    100-199 #                              3
    200-299 ##                             6
    300-399 ############################## 110
    400-599                                0
    600-999                                0
      1000+                                0
structure
       0-49 ######                         10
      50-99 #############                  21
    100-199 ###########                    18
    200-299 ###########                    18
    300-399 ############################## 47
    400-599 ##################             28
    600-999 #                              2
      1000+                                0
```
<!-- chunks:end -->
### D11 · My decision

#### Spot-check observations

| No. | Strategy | Document / Page | Tokens | Makes sense alone? | Problem observed |
|---:|---|---|---:|---|---|
| 1 | Structure | Press Release Page, p.1 | 385 | Partially | Starts mid-document and ends with incomplete text. |
| 2 | Structure | PM-Vidyalaxmi Implementation Memorandum, p.2 | 529 | No | OCR text is badly garbled. |
| 3 | Structure | PM-Vidyalaxmi Implementation Memorandum, p.4 | 296 | Partially | OCR errors affect names and words. |
| 4 | Structure | PM-Vidyalaxmi Implementation Memorandum, p.6 | 355 | No | Malformed OCR layout makes the content difficult to understand. |
| 5 | Structure | RS_Session_260_AU_768_B, p.1 | 77 | Yes | Clean table, but very small chunk. |
| 6 | Fixed | Education Loan for Masters Degree Abroad, p.1 | 399 | Partially | Mixes website navigation, main content and tables. |
| 7 | Fixed | Education Loan Scheme, p.1 | 399 | Partially | Table content is split and incomplete. |
| 8 | Fixed | PM-Vidyalaxmi Implementation Memorandum, p.6 | 58 | No | Very short fragment without enough context. |
| 9 | Fixed | Welcome to PM-Vidyalaxmi Portal, p.1 | 399 | No | Mixes navigation text and institute-list data. |
| 10 | Fixed | RS_Session_246_AU1087_1.7, p.1 | 85 | Yes | Clean and understandable table, but small chunk. |

#### Question-answer comparison

**Question: What is PM-Vidyalaxmi and who is eligible?**

- Structure chunk 19 (page 1, 401 tokens) explains that PM-Vidyalaxmi provides collateral-free and guarantor-free education loans to students admitted on merit to QHEIs in India. Students from all family income groups are eligible for the education loan.
- Fixed chunk 188 (page 1, 397 tokens) contains related scheme information but cuts off the eligibility sentence, so it cannot independently provide the complete answer.

#### My decision

**Selected strategy:** `structure`

**Target chunk size:** 400 tokens

**Overlap:** 60 tokens

**Reason:** Structure-aware chunking preserves headings and related content more effectively. The PM-Vidyalaxmi eligibility example shows that a structure chunk can provide a complete answer, while a fixed chunk may split important information. Although fixed chunking gives more consistent sizes, structure chunking is more useful for semantic retrieval and question answering.

#### One thing that went wrong today, and how I fixed it

The spot-check output initially caused a Unicode encoding error in Windows PowerShell when displaying the ₹ symbol. I fixed it by setting Python output encoding to UTF-8:

```powershell
$env:PYTHONIOENCODING = "utf-8"
```

#### Improvements to consider

- Investigate the 26 structure chunks exceeding the 400-token target.
- Review the 2 tiny chunks and 2 duplicate chunks.
- Improve OCR extraction for scanned and poorly formatted documents.
- Preserve table and list boundaries without allowing chunks to become excessively large.

### Day 12 – Corpus Embedding

- Embedding model: `gemini-embedding-001`
- Dimensions: 768
- Chunking strategy: `structure`
- Total chunk texts: 142
- First batch: 32 embedded, 2 API requests, 10,916 tokens, 18 seconds
- Remaining batch: 110 embedded, 7 API requests, 28,577 tokens, 62 seconds
- Total embedded: 142
- Total tokens: 39,493
- Total API requests: 9
- Final cache verification: 142 cached, 0 to embed, 0 API requests

**Result:** Successfully embedded the complete corpus. Re-running the script confirmed that cached embeddings are reused without additional API requests.

## D12 · Embedding models compared

<!-- embeddings:start -->
| Model @ size | Hit@5 | MRR | Vectors | MB | ms per question | Best score: answerable (median) | unanswerable (max) |
|---|---:|---:|---:|---:|---:|---:|---:|
| gemini-embedding-001 @ 768 | 100% | 0.56 | 144 | 0.4 | 177 | 0.75 | 0.73 |
| gemini-embedding-2 @ 768 | 100% | 0.79 | 144 | 0.4 | 170 | 0.77 | 0.74 |
| gemini-embedding-001 @ 256 | 100% | 0.69 | 144 | 0.1 | 389 | 0.81 | 0.81 |

Rank of the first right chunk for every answerable question (- = not in the top 20):

| # | Question | gemini-embedding-001 @ 768 | gemini-embedding-2 @ 768 | gemini-embedding-001 @ 256 |
|---|---|---:|---:|---:|
| 1 | What is PM-Vidyalaxmi and who is eligible? | 4 | 1 | 4 |
| 2 | What is the moratorium period on SBI education loans? | 1 | 1 | 1 |
| 3 | Who qualifies for the Central Sector Interest Subsidy? | 1 | 1 | 1 |
| 4 | I need ₹20 lakh for a 2-year MS in Germany; my family income is ₹6 lakh and we own a house. Compare 3 education loan options with EMI, total interest and collateral needed. | 3 | 1 | 2 |
| 5 | Compare collateral rules for education loans of ₹7.5 lakh and ₹15 lakh at SBI and Bank of Baroda. | 4 | 4 | 4 |
| 7 | What margin money do I need for an education loan to study abroad? | 2 | 3 | 1 |
| 8 | Does interest accumulate during the moratorium period, and how does it affect my EMI? | 2 | 1 | 1 |
| 9 | Can I receive an interest subsidy if my family income is below the scheme's annual income limit? | 1 | 1 | 1 |
| 10 | Which documents should I prepare when applying for an education loan for an MS in Germany? | 4 | 2 | 4 |
<!-- embeddings:end -->

### D12 · Embeddings

- First full corpus embedding: 142 chunk texts, 9 API requests, approximately 1.33 minutes (80 seconds).
- Second run: embedded=0, requests=0 (all embeddings served from cache).
- Model comparison:
  - `gemini-embedding-001` @ 768: Hit@5 100%, MRR 0.56.
  - `gemini-embedding-2` @ 768: Hit@5 100%, MRR 0.79.
  - `gemini-embedding-001` @ 256: Hit@5 100%, MRR 0.69.
- I chose `gemini-embedding-001` at 256 numbers because all three configurations achieved 100% Hit@5, and 256 dimensions uses the least storage (0.1 MB).
- Gemini 2 @ 768 achieved the highest MRR (0.79), while Gemini 001 @ 256 provides the smallest vector storage.
- No answerable question was missed at Hit@5. Question 6 was intentionally unanswerable.
- Best score of unanswerable question 6 for the selected model: 0.81.
- Lowest best score of an answerable question for the selected model: 0.711.

### One thing that went wrong today, and how I fixed it

- Initial retrieval evaluation returned incorrect Hit@5 results because document-name normalization did not handle punctuation and separators consistently.
- Fixed the normalization by removing all non-alphanumeric characters before matching document names.
- Re-ran the comparison and verified the corrected results.
### Vector Search — Retrieval Score Comparison

| Query | Top Similarity Score |
|---|---:|
| What is PM-Vidyalaxmi and who is eligible? | 0.8126 |
| Will my loan be approved? | 0.5921 |

Score gap: 0.2205

The relevant query scores significantly higher than the
unanswerable query. These scores will help calibrate the
retrieval refusal threshold.

## D13 · The index: recall against speed

<!-- index:start -->
144 vectors, 50 queries, k = 10.

| Search | recall@10 | p95 ms | median ms |
|---|---|---|---|
| Exact (no index) | 100% | 58.4 | 40.0 |
| HNSW, ef_search = 10 | 100% | 86.0 | 40.6 |
| HNSW, ef_search = 40 | 100% | 43.4 | 40.0 |
| HNSW, ef_search = 100 | 100% | 71.3 | 40.6 |

EXPLAIN ANALYZE (ef_search = 10):

```
Limit  (cost=90.96..90.99 rows=10 width=12) (actual time=0.515..0.516 rows=10.00 loops=1)
  Buffers: shared hit=373
  ->  Sort  (cost=90.96..91.18 rows=87 width=12) (actual time=0.513..0.514 rows=10.00 loops=1)
        Sort Key: ((embedding <=> '[...]'::vector))
        Sort Method: top-N heapsort  Memory: 25kB
        Buffers: shared hit=373
        ->  Seq Scan on chunks  (cost=0.00..89.08 rows=87 width=12) (actual time=0.057..0.487 rows=144.00 loops=1)
              Filter: ((embedding IS NOT NULL) AND ((strategy)::text = 'structure'::text))
              Rows Removed by Filter: 165
              Buffers: shared hit=373
Planning:
  Buffers: shared hit=1
Planning Time: 0.113 ms
Execution Time: 0.546 ms
```
<!-- index:end -->
## D13 · Search

### Retrieval evaluation

- Question 1: Top matching result at rank 1, score 0.8126.
- Question 6 (unanswerable): Top score 0.5921.
- Score gap: 0.2205.

### Filter test

- Filter tried: `?doc_kind=guideline`
- Result: 3 results returned successfully (HTTP 200).
- Invalid filter: `?Bad-Name=test` → HTTP 400.

### HNSW tuning

- `ef_search` kept: 40.
- Reason: 100% recall@10 and the lowest measured p95 latency (43.4 ms) among the tested HNSW settings.
- Note: EXPLAIN ANALYZE chose a sequential scan for the small 144-vector dataset, so HNSW performance was not independently demonstrated by that query plan.

### Live production verification

- Live URL: https://prince28-fin05-loanlens.onrender.com/v1/search
- Question: What is PM-Vidyalaxmi and who is eligible?
- HTTP status: 200 OK.
- Results returned: 3.
- Top similarity score: 0.8121.
- Response time: 0.341 seconds (341 ms), measured while awake.

### One thing that went wrong today, and how I fixed it

The initial live URL `https://loanlens.onrender.com` returned HTTP 404.
I checked the repository README and GitHub workflow, identified the correct URL as `https://prince28-fin05-loanlens.onrender.com`, and retested.

The correct URL initially returned 404 for `/v1/search` because Render was running an older commit.
The GitHub Actions deployment completed successfully, Render deployed commit `76ae89e`, and the live search endpoint returned HTTP 200.
