# Sentinel 2.7 implementation and verification
Team War Lords · Virtusa Jatayu Season 6 · Stage 2

## 1. Summary
The customer portal now combines transaction review, a support inbox, browser security and profile preferences. Staff can review customer evidence, request information, escalate and export versioned investigation reports. Managers can compare the unchanged scoring policy with an offline candidate on identical synthetic test records. All actions are simulated. No production deployment, external communications or live model replacement occurred.

## 2. Starting architecture
The supplied Stage 2.6 workspace had a React/Vite frontend, single-origin FastAPI service, SQLite WAL, role-bound sessions and tools for CSV/JSON ingestion, personal history, NetworkX, Isolation Forest and human case decisions. The original Streamlit V3.1 source was unavailable. The baseline in this report refers to the existing Stage 2.6 implementation. Before edits, 58 tests and all four role journeys passed. The 900-row benchmark matched the stored evaluation file.

## 3. Customer experience
Four sections share an authenticated account scope. The transaction list filters backend records locally. PDF statements use whole paise, IST day boundaries and mask account identifiers. The ledger contains only outgoing transfers. Approved transfers contribute to debits. Pending and declined amounts appear for reference. Credits and balances are unavailable. My Tickets links customer reports, replies and appeals. Security Centre shows server session registrations and successful sign-ins. The browser label comes from the user agent. Profile saves name and layout preferences.

## 4. Interfaces
All roles use local-time greetings and retain theme controls. The customer toolbar uses bottom navigation on small screens. Staff use the existing drawer. Responsive metric rows, loading placeholders, error recovery and keyboard-accessible native dialogs were exercised in Chromium. The live view polls every 12 seconds while visible on relevant pages and refreshes on focus. Notifications are in-app. The activity feed shows the latest 15 staff updates.

## 5. Investigation and decision support
The three specialist tools still assess normal behaviour, transaction velocity and network links. The Investigation Agent retains the original 25/20/20/15/10/10 scoring weights. docs/policy.json accepts only six positive whole percentages summing to 100. Changes are server-controlled. A custom version is derived from the new weights. Validate any alternate policy with frozen fixtures and fresh holdouts before adoption. Saved scores and evidence remain intact.

An audit-linked snapshot captures transfer details, initial score, risk reasons, relevant same-account history, submitted ticket references, context, missing evidence, contradictory signals and the decision plan. It compares up to 40 earlier resolved payments on the same account and surfaces up to three sharing at least two of recipient, band, trigger, amount within 25% and changed attributes. The match count expresses descriptive similarity. It has no direct weight in the original fraud score. Current device concerns, verified portal sign-ins and earlier alerts are contextual. Payment devices and browser registrations have distinct identifiers. No unsupported attribution is made.

The deterministic Decision Support Agent prioritises verification, specialist review or closure checks. Each action cites evidence IDs, policy, rationale, confidence limitations, impact, approval and outcome. Customer notes and text evidence remain untrusted, separate from the plan. No LLM is involved. Only authorised people record dispositions, reasons and overrides. Reports are immutable per audit event. Missing analysis has an explicit fallback and safe retry. Backfilled versions represent current state at migration time.

## 6. Offline optimisation
The original Isolation Forest uses 80 trees, a fixed draw of 720 normal-like samples and seed 731. It provides a diagnostic. The deployed referral threshold is 70 on the six-factor index after escalation floors. Of the original 50 misses, 42 were rapid transfers and 8 were value spikes. Fourteen false alerts comprised 12 large purchases and two travel examples.

The challenger uses 15 features derived from the transaction and prior history, including amount ratio, hourly and daily velocity, timing, gap, spend, device, country and recipient changes plus anomaly and network indices. It excludes account IDs, raw payee identifiers, case outcomes, ticket text and scenario labels. Features are numeric and finite. Missing gap has an explicit indicator. Real declines, geolocation, failed-login histories and verified compromises are unavailable as aligned labelled predictors.

The personal-v2/disjoint-24 synthetic generator supplies independent target histories. Training uses 14 accounts and 2,880 targets, validation five accounts and 1,080 targets, test five accounts and 1,800 targets. Seeds and account groups are recorded in docs/candidate.json. Training, validation and test use disjoint groups. No exact test feature vector matched either earlier split. Each draw retains 84 suspicious scenarios per 180 targets. There was no test resampling. This benchmark is far more fraud-heavy than ordinary bank traffic. Some scenarios are deliberately easy to separate. It cannot estimate performance on live traffic or temporal drift.

The search covers the existing policy cut, a new Isolation Forest, three scaled logistic regressions, three random forests and three gradient-boosting settings. Scaling fits on training data. Logistic and random forest classifiers use balanced weights. The new Isolation Forest fits legitimate training rows. Other third-party boosters and SMOTE were unnecessary for this small synthetic grid. Runtime models load no uploaded or pickled estimators. The research script writes and reloads only its own local artifact, then checks prediction equality. Validation permutation importance describes average precision loss. Correlated inputs can share importance.

## 7. Evaluation results
| Metric | Supplied | Reproduced (900) | Existing (1,800) | Offline (1,800) | Target | Status |
|---|---:|---:|---:|---:|---:|---|
| Accuracy | 92.89% | 92.89% | 91.83% | 96.78% | ≥ 95% | Met |
| Precision | 96.35% | 96.35% | 96.02% | 97.57% | ≥ 95% | Met |
| Recall | 88.10% | 88.10% | 86.07% | 95.48% | ≥ 95% | Met |
| F1 | 92.04% | 92.04% | 90.77% | 96.51% | ≥ 95% | Met |
| False positive rate | 2.92% | 2.92% | 3.13% | 2.08% | ≤ 3% | Met |

The baseline was reproduced independently. Compare the last two numeric result columns to assess the candidate on the same 1,800 records. It missed 38 value spikes and falsely flagged 20 large purchases. The candidate exchanged higher sensitivity to repeated payments for slightly more missed value spikes than the policy on that holdout. Its ROC-AUC was 0.9971, trapezoidal PR-AUC 0.9967 and Brier score 0.0586. The training F1 was 96.64%, validation F1 96.41% and test F1 96.51%. Wilson 95% intervals are 93.85–96.69% for recall and 1.35–3.20% for false positives. Point estimates meet all five goals. Both intervals cross their targets. The generator produces related patterns even when accounts differ. No real-world probability calibration or performance guarantee is supported.

## 8. Operating point
The validation grid used 99 thresholds per setting in steps of 0.01. Feasible thresholds take precedence. Rank by combined target shortfall, then recall, F1, false positives and distance from 0.50. The depth-3 random forest with 120 trees and seed 2137 won at 0.50. The model and cut were fixed before accessing holdout labels. The validation slider cannot alter production decisions. The classifier score has no established probability interpretation.

## 9. Storage and migration
Startup adds devices, logins, preferences, concerns, updates, alerts, investigations and evaluations. Indexes cover customer history and device, ticket and report lookups. An immediate SQLite write transaction serialises changes. Revision checks reject stale replies. Original case, appeal, notice and audit tables remain authoritative. On a disposable copy, two consecutive starts retained all original rows and produced 118 available case snapshots. Integrity and foreign key checks passed. A restored backup matched the original.

## 10. API changes
The existing /api session, events, case and manager decision routes remain. Customers use GET /api/hub and /api/statements, POST /api/preferences, /api/password, /api/device, /api/security-report, /api/alerts/read and /api/events/{id}/report. GET /api/concerns returns role-scoped summaries. GET and POST /api/concerns/{ref} retrieve and advance a timeline. Staff use GET /api/staff-alerts, /api/events/{id}/reports and /api/reports/{id}/pdf. POST /api/events/{id}/reports/retry retries unavailable analysis only. The manager alone reads /api/research and /api/evaluation.

## 11. Security
Identity comes from the server session. Protected mode uses secure HttpOnly SameSite cookies. Device changes require password verification. Protected changes revoke other sessions. Shared demo passwords remain fixed. An appeal is manager-only on the staff side. Sensitive routes enforce request and rate limits. Evidence accepts plain TXT up to 8 KiB, rejects binary control characters and is rendered as text. Statements and exports are audited. All data is synthetic. Rotate credentials previously shown in screenshots before any protected use. Changing environment variables alone does not reset existing database hashes.

## 12. Source changes
Added files include platform/care.py, platform/docs/RELEASE.md, platform/docs/candidate.json, platform/docs/policy.json, platform/documents.py, platform/investigation.py, platform/journey_check.py, platform/research.py, platform/tests/test_care.py, platform/tests/test_research.py, platform/web/src/Care.jsx, platform/web/src/Experiment.jsx, platform/web/src/Reports.jsx, platform/web/src/care.css.

Updated files include README.md, platform/Dockerfile, platform/api.py, platform/browser_check.py, platform/docs/ARCHITECTURE.md, platform/docs/VERIFICATION.md, platform/engine.py, platform/ingestion.py, platform/requirements-dev.txt, platform/requirements.txt, platform/schema.sql, platform/storage.py, platform/tests/test_storage.py, platform/web/src/Metrics.jsx, platform/web/src/Portal.jsx, platform/web/src/Review.jsx, platform/web/src/base.jsx, platform/web/src/main.jsx. Frontend build assets were regenerated under platform/web/dist.

## 13. Verification and performance
Linux, Python 3.12.14 and Chromium 156. All 70 automated tests passed with no skips. The original and extended browser journeys passed. The frontend clean install, Vite build, Ruff lint and Compose validation passed. Docker used a temporary build-only CA mount for the cloud proxy. Initial non-root startup exposed restrictive source file permissions. The Dockerfile now permits runtime reads and keeps the writable data directory private to the service account. A fresh isolated container served the frontend and health check, accepted the manager demo login and returned the experiment results.

The container startup test covered API and page delivery. The browser suites exercised the final compiled assets directly with FastAPI. The browser regression uncovered a separate confirmation issue. Replacing the transaction dialog during an update could clear the manager success message. Keeping the current transaction mounted fixed the issue. The test now waits for the case badge specifically, avoiding a second beneficiary badge.

The API timing check ran 15 sequential pairs with FastAPI TestClient on copies of the same database. Values are median / maximum. Customer events plus notices changed from 9.02 / 14.72 ms to 9.49 / 12.77 ms. Manager events plus profiles changed from 41.02 / 89.67 ms to 45.27 / 117.04 ms. Four customer calls including the hub and tickets took 18.27 / 34.94 ms sequentially. Browser requests are concurrent. These samples exclude network latency and page rendering. Shared CPU and small sample sizes preclude a performance claim.

The QA bundle includes a short report per component, raw test logs, screenshots and machine-readable evaluation data. Checks use disposable fixtures. The CSV confirmation bug was fixed by binding the first payment per account to its actual predecessor and later rows to the same batch. The test forces preview and commit into different seconds. Undefined precision when there are no predicted positives is displayed as unavailable. A mobile navigation contrast issue and clipped comparison table were corrected. The first Docker build exhausted temporary space and interrupted testing. The interrupted tests were rerun following recovery.

## 14. Screenshots
The evidence bundle contains the four role views, customer support and security screens, the case report, curves and mobile comparisons. Screenshot filenames use viewport width in CSS pixels. Only synthetic data appears.

## 15. Limits and outstanding checks
- Partially verified UI. Six widths and both themes were exercised in Chromium on Linux. Other browser engines, physical touch devices, screen readers, WCAG certification and Windows execution remain unverified.
- The original service has no MFA provider, trusted location feed, full account balance ledger or identity-verification integration. These remain unavailable. This release offers step-up password verification and revocation.
- Synthetic prototype only. SQLite and TXT evidence rely on host storage protection. Production encryption at rest, key rotation, formal retention policy, identity integrations and multi-instance rate limiting require deployment work.
- Customer and ticket lists paginate in the browser. Case snapshots run as bounded local queries inside the transaction. FastAPI runs synchronous handlers and PDF generation in its worker pool. There is no durable background job queue. Long-running or high-volume workloads have not been validated.
- Historical comparisons support review and are constrained to the same account. Confirmed cases have no automatic effect on retraining. Use an independently labelled out-of-time dataset with realistic prevalence before considering the challenger. The earlier Stage 2.6 policy remains active.
- The project contains the earlier Stage 2 implementation and its 19 project skills. Parity against the unavailable V3.1 source and a live cloud deployment were not tested.

## 16. Run and reproduce
Extract the project ZIP and follow README.md for Windows or Linux. From platform, create a Python 3.12 virtual environment, install requirements.txt, set BFI_DEMO=1 for a private demo and run python -m uvicorn api:app --host 127.0.0.1 --port 3000. Open http://127.0.0.1:3000 and use the demo account selector. Frontend assets are included. Install requirements-dev.txt for tests. Run python -m unittest discover -s tests -v, python browser_check.py and python journey_check.py. Run python engine.py to reproduce the original benchmark. Run python research.py to regenerate the candidate and restart the service to ingest its result.

## 17. Deployment and rollback
For a single Render Docker service, use platform as the root, . as build context, ./Dockerfile and /api/health. BuildKit is required. Keep protected mode behind HTTPS, provide four distinct first-start secrets and set BFI_DB to a writable persistent disk. An ephemeral instance can lose SQLite state. The container runs as UID 10001. Demo mode exposes test credentials, so keep it private.

Quiesce writes, back up SQLite including WAL contents using its backup API and retain the matching prior application image. Upgrade a copy. Compare row counts, run integrity and foreign-key checks and verify login, a report and a statement before switching. To roll back, stop writes, preserve any new activity for reconciliation, restore the untouched backup to a separate location and point the older application to that copy. No remote service or original ledger was changed.
