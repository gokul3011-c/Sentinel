> For the Stage 2.7 changes and latest evidence, read [RELEASE.md](RELEASE.md). The earlier design and tests follow below.

# Verification record

Tested on Linux with Python 3.12.14, Node 24.22.3, Chromium and disposable SQLite databases. The platform is a new build based on the supplied presentation. No V3.1 source or existing tests were available. Windows instructions are provided for Python 3.12 but were not executed on Windows.

## Behavioral checks with fixed reference profiles

| Demonstration | Observed | Deck |
|---|---|---|
| A000 normal ₹1,700 at two per hour | 0.00 Low | 0.18 Low |
| A000 ₹1,700 at 23 per hour | 75 High | 75 High |
| A000 23 equal payments | ₹39,100, 11.5× usual | ₹39,100, 11.5× usual |
| A000 ₹75,000 takeover | Base 53.00, floor 95, final 95 Critical | Base 72.38, floor 95, final 95 Critical |

The different underlying scores are expected with a reconstructed normalizer, history and model. No fixture-specific adjustment was added to force a match. Stage 2.6 uses the revised six-factor weights. The original escalation rules remain independently tested.

## Independent evaluation

Run python engine.py from platform to reproduce docs/evaluation.json on stdout. Seed 731 generates 720 training observations. The manager report uses five runs of 180 targets at seeds 9100, 9200, 9300, 9400 and 9500. Each uses the next seed for background history. The same 900 labeled targets and seeded timelines were used for both policies. The threshold is 70.

| Policy | TP | TN | FP | FN | Accuracy | Precision | Recall | F1 | Average precision |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Prior five factors | 369 | 469 | 11 | 51 | 93.11% | 97.11% | 87.86% | 92.25% | 94.65% |
| Six factors with escalation | 370 | 466 | 14 | 50 | 92.89% | 96.35% | 88.10% | 92.04% | 95.74% |

Of 420 suspicious targets, the revised policy missed 42 rapid transfers and 8 value spikes. The 14 false alerts among 480 legitimate targets comprised 12 large purchases and 2 travel payments. False positive rate was 2.92% and alert volume was 426.7 per 1,000 on this deliberately enriched sample. Isolation Forest alone had average precision 66.38%. The benchmark history generator predates the new factors and lacks local hours and payees on historical payments. The time and beneficiary factors therefore use the reference fallback on this benchmark. Separate tests exercise learned time and payee behaviour. The comparison is descriptive. The generator correlates with existing rules and does not establish performance on bank records.

The manager's threshold comparison now applies each hypothetical cutoff consistently to both predicted classes. The previous code used 70 for the predicted class even when calculating correctness at a different cutoff. Results at the live cutoff of 70 are unaffected by that fix. See evaluation.json for per-seed and scenario counts.

## Six-factor replay

The baseline passed all 46 Python tests. A frozen copy of the demo ledger contained 1,226 events, 118 cases and five review tickets. The old scorer reproduced every recorded score, band and primary reason. Event ID, timestamp, account history and model seed were held constant. Rebuilding prior history matched the saved eligible counts, median, hourly and daily rates on every event. With the six-factor policy, 1,078 scores and 875 primary reasons changed. Of the 224 band changes, 168 Medium events became Low and 56 Low events became Medium. Counts at or above 35 changed from 311 to 199. All 85 High and 33 Critical events retained their bands, with 118 referrals at 70 and 33 at 90. All 118 referrals had an explanation. No stored scores or decision records were rewritten.

The worked example has 20 eligible daytime transfers of ₹500, two per active hour with 30-minute gaps. A further 22 transfers total ₹30,000. The ₹15,000 transfer follows after 20 seconds at 03:00 to a new beneficiary. The resulting 23 transfers total ₹45,000. The six indices are 100, 100, 100, 100, 100 and 80, giving a weighted and final score of 98. The highest minimum of 90 adds no points.

## Original regression sample

Call evaluate() for the earlier benchmark. Seed 8026 generates 180 labeled test targets across six scenarios. Seed 8027 constructs separate histories for the targets, with 14 days of cleared activity, varying typical counts and timestamped recent payments. History generation uses each scenario's frequency to create the preceding events. The activity function computes the window features from these timestamps before scoring. Labels do not enter the scorer.

| Test at threshold 70 | True positives | True negatives | False positives | False negatives | Accuracy | Precision | Recall | F1 | Average precision |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Synthetic personal history | 70 | 93 | 3 | 14 | 90.56% | 95.89% | 83.33% | 89.17% | 94.74% |
| Original reference profiles via evaluate(False) | 76 | 95 | 1 | 8 | 95.00% | 98.70% | 90.48% | 94.41% | 98.36% |

The personal history evaluation missed 14 of 84 suspicious examples. The same labeled targets use different history assumptions across rows. Scenario definitions correlate with rule conditions. These results do not establish real-world performance or improvements. No thresholds were tuned on the test targets.

## Before and after on the previous Stage 2 demo

All 26 pre-change tests passed. The previous engine reproduced 1,281 stored synthetic scores and reason labels. Replaying identical IDs, amounts, input contexts and timestamps in chronological order with Stage 2.2 changed 1,169 scores and 489 primary labels. At the 70-point boundary, referrals went from 139 to 62. Of the 77 no longer referred, 45 had supplied burst counts unsupported by the actual timeline and 32 no longer met the extreme amount rule with personal medians. All 54 Critical and 8 other High cases remained referred. One Low became Medium. No new referrals appeared on that replay. This is a behavior comparison on unlabeled demo data. The refreshed demo additionally seeds explicit payment sequences that demonstrate bursts.

## Checks performed

- 58 Python tests cover the six-factor example, independent gaps and counts, spend boundaries, time profiles, beneficiary trust, archived comparisons, threshold matrices, escalation locking, manager decisions, customer notices and appeals, concurrent duplicate appeals, read-only investigation replay, baseline percentiles, manager-only evaluation, independent reviewer ownership, CSV and JSON file validation, duplicate prevention, import rollback, portal mismatch, history eligibility, rolling counts, varying imported payments, evidence snapshots, formula weights, threshold boundaries, normal and varying transfers, escalation interactions, graph evidence, agent permissions, synthetic evaluation, input errors, customer isolation, expired and revoked sessions, protected settings, throttling, idempotent concurrent retries, rollback, database reopening, audit history and case transitions.
- Playwright uses four isolated browser sessions. The manager checks light and dark themes, a responsive transaction risk gauge and case replay, a heatmap, filters, metrics and hypothetical thresholds. The employee previews CSV and JSON data, imports a sample, inspects evidence and decides a case. The employee also escalates a separate case. A mobile customer opens a fraud notice, filters by status and sends an appeal. The manager resolves both tickets. The customer sees the approval notice and signs in under another account. The administrator verifies audit and access changes. The employee also checks all six contributions on the read-only example. The suite covers widths 320, 390, 768, 1024, 1400 and 1440 pixels.
- The React production build uses locked frontend dependencies. npm audit reported no known vulnerabilities in that dependency tree at verification time. Ruff checked Python sources. The FastAPI test client emits a deprecation warning about httpx support in a future release.
- The prior Stage 2 build validated Docker Compose configuration. A non-root container served the UI and health endpoint with HTTP 200. In the Cloud environment a temporary Dockerfile provided the environment CA to npm and pip through build secrets. No certificate is in the project or image layers.

No production deployment, external bank integrations or live financial actions were performed.


## Earlier transaction review update

The portal migration was tested on a separate SQLite copy, with identical event, case and audit records. A read-only replay of 1,226 previously saved events recovered 1,226 transaction baselines. The replay found zero changes in risk scores, reasons, risk bands, components, weighted bases or escalation floors. The 900-target evaluation reproduced evaluation.json unchanged. This checks compatibility with the prior Stage 2 implementation only.


## Earlier manager review migration

The change began with 43 passing Python tests. After adding tickets and notices, the SQLite copy passed the integrity check. All 1,226 events, 118 cases and prior audit rows matched the previous database. Two existing fraud declines received notices. The demo has 24 isolated customer accounts, three employees, one manager and one administrator.
