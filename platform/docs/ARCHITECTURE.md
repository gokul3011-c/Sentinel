> For the Stage 2.7 changes and latest evidence, read [RELEASE.md](RELEASE.md). The earlier design and tests follow below.

# Architecture and evidence model

The React client uses one FastAPI origin. FastAPI reads a hashed session, validates typed requests, checks role and account scope, then calls the Python engine. SQLite stores the input, complete evidence snapshot, case and timeline. No external API, payment processor or LLM receives a record.

## Scoring contract

Stage 2.6 implements the revised six-factor specification. The weights and bands were supplied. The normalization curves, lookback periods, history requirements and new combination rule are prototype policy choices. They require further validation. A score is an investigation priority index.

| Factor | Weight | Index before clipping to 0–100 |
|---|---:|---|
| F · Frequency | 25% | 100 × (1 − elapsed seconds / typical gap) / 0.95. Round the clipped index to the nearest 5 points. Missing previous payment gives 0, simultaneous payments give 100. |
| A · Historical amount | 20% | 15 × (amount / median amount − 1) |
| C · Count | 20% | 25 × (max(hour count / H, day count / D) − 1). The strongest window contributes once. |
| S · Cumulative spending | 15% | 20 × (rolling hourly sum / median active-hour total − 1) |
| B · Beneficiary | 10% | 0 for the primary recipient or a recipient in eligible history. Otherwise 100. |
| T · Local transaction time | 10% | Split local hours into six four-hour periods beginning at midnight. Multiply max(0, 1 − fraction of eligible transactions in this period / 0.10) by 80 with 8–29 timed samples or 100 with at least 30. With insufficient history use 80 outside 06:00–22:59 and 0 otherwise. |

Round each index to two decimals before weighting. Keep up to four decimal places for each contribution. Round the decimal sum once to two places with ties rounded up. Final score = max(weighted score, highest triggered minimum). Minima never stack. The displayed escalation increment is the difference between final and weighted scores.

Low starts at 0 (allow), Medium at 35 (monitor), High at 70 (hold for review) and Critical at 90 (urgent investigation). The last two bands open cases. A named human reviewer decides the simulated disposition. No money moves.

| Condition | Floor |
|---|---:|
| Amount ≥20× median | 75 |
| Count ≥5× median and ≥10 in the last hour | 75 |
| New device, unfamiliar country and either a changed IP or recipient different from the primary reference payee | 85 |
| At least 5 account payments in 5 minutes, at least 5× usual hourly spending, and the current beneficiary is new | 90 |
| Same takeover conditions plus amount ≥6× median | 95 |
| Synthetic watchlist R777, D777 or 192.0.2.250 | 95 |

## Five agents and the planner

The planner in prepare, analyze_many and complete controls execution. It batches model calls and hands off data to five bounded Python agents. They are deterministic except for the trained ML calculation, which uses a fixed seed. No agent can move funds or authorize a disposition.

1. Behavioral Analysis reads trusted profile medians, familiar context and local hour. E1 records differences.
2. Transaction Monitoring uses the hourly observation, amount ratio and frequency ratio. An 80-tree Isolation Forest scores these ratios, night indicator and novelty count. E2 records the anomaly index and relative deviations.
3. Network Intelligence uses NetworkX adjacency, deduplicates shared accounts and checks three entities against the synthetic watchlist. E3 records links and ambiguity. A link alone cannot prove wrongdoing.
4. Investigation selects identity, velocity, value, shared link and watchlist checks from prior findings. It rejects missing or out-of-range components, retains every triggered floor and computes E4.
5. Decision Support derives E5 from risk, novelty and links. It recommends follow-up only. Review and disposition are separate authenticated human actions.

Each event has a closed set of four read-only tool calls for history, window, graph and watchlist. Invalid capabilities raise errors. The tool interfaces accept validated synthetic fields only. The scoring pipeline does not execute analyst comments. A failed analysis cannot commit a partial event. Evidence IDs are local to the event and version. The agents have no external autonomy or generative reasoning.

## Data boundaries

The 24 accounts have reference profiles from 60 synthetic amounts and 30 hourly counts each. The reference graph represents familiar devices, IPs and recipients, including a shared recipient per group of four. It stays fixed during simulations. This prevents a submitted device from immediately becoming trusted. The takeover safeguard still checks the primary reference payee. An additional beneficiary can be familiar for B while remaining different from that primary payee.

### Payment history and frequency

FastAPI assigns the timestamp and reads the same account's preceding 30 days in the database write transaction. All earlier committed events count, including ones in the same second. The left boundary of each time window is excluded. Each new payment increments all three counts exactly once, even on concurrent retries with the same key. The stored evidence includes the window counts, baseline, sample size, factors, applicable rules and reason at scoring time. Old events retain their recorded evidence and scores.

Only payments at least 24 hours old marked Cleared or Low with no case are eligible for typical behavior. Open, under-review and confirmed fraud cases cannot normalize a burst. With at least eight eligible payments spanning at least three UTC days, use the median amount in paise, median count per active UTC clock hour H and median count per active UTC day D. Inactive blocks are excluded. Smaller samples use the reference median, H from the reference and D equal to 2 × H. Rolling windows are independent of the clock buckets.

The typical gap is the median of consecutive positive intervals up to an hour among eligible payments if there are at least three such gaps and sufficient personal history. Otherwise use 3,600 / H seconds. The elapsed gap uses the last preceding transaction, including those still in review. The hourly spending baseline falls back to reference median × reference hourly rate. Counts and spending include the current transaction once. Stored times are UTC seconds and display in IST. Simulations supply the local hour independently of the ledger timestamp.

The burst simulator spaces its inputs evenly across an hour using the reference profile, actual running totals and elapsed simulated seconds. The separate illustrative transaction uses an isolated history. Neither saves ledger entries. Validated file imports use ingestion time and file order. The digest includes the prior transaction timestamp and the scored preview, so a changed score or history requires a fresh preview.

The Isolation Forest index and network links remain available as diagnostics. Neither adds points directly. The synthetic watchlist still sets a minimum. Stored Stage 2.2 results retain their original five weights. For historical comparison the server reconstructs the prior 30 days by earlier event IDs and audit actions that preceded the original score. Current snapshots replay their own saved inputs. A comparison cannot change the original score or open or close a case.

SQLite uses WAL, foreign keys and immediate transactions for protected writes. The actor and request UUID uniquely identify submissions. A matching replay returns the existing ID. Conflicting content returns 409. The event ID uniquely identifies a case. An employee claims an Open case to enter Review. Only the reviewing employee can clear or decline it. If the recorded score is at least 90, that employee may instead hand the case to the manager. A disabled owner can be replaced by a new employee claim. Each action after claiming requires a reason.

A pending escalation leaves the case in Review. Staff see Escalated and the customer sees Pending review. A pending appeal leaves the case in Fraud. Staff see Appealed and the customer sees Declined. Each ticket uses a distinct ID so an escalation decision cannot resolve a later appeal. The database limits each event to one ticket of each kind and one unresolved ticket at a time. The API checks ownership and prior state in the write transaction. For open payment tickets a score of at least 90 requires the manager. A lower score requires an employee, including previously saved lower-risk referrals. Both outcomes require a reason. A fraud decline can be appealed once, even if the manager originally declined the payment. New appeals require confirmation alone. Historical free text stays hidden from employees.

The employee and manager detail response includes a workflow snapshot read in one SQLite transaction. The UI refreshes the open record every 1.5 seconds while visible, and 350 ms while a run is known to be active. A payment report or appeal queues a FastAPI background task after commit. Each review_runs row records one attempt with its ticket, progress, timings and final trace. The five stages use the saved event and its recorded activity with the installed engine. A failed step stops subsequent checks. A job with no progress for 90 seconds becomes eligible for explicit retry. The system preserves previous attempts and the original payment evidence. A running evaluation prevents a final decision. A failure permits manual investigation. Retry and decision writes use immediate transactions. The checks perform no financial operations.

Team alerts come from recorded audit entries. Posted indicates an in-app entry, with no inference that a reviewer read it. The customer notices separately record read times. The manager queue draws pending cases from the payment feed and completed decisions from resolved tickets, including a decline followed by a separate successful appeal.

Notices are stored with the decision and scoped through the transaction account. Startup adds missing fraud notices for existing declined cases. The customer portal checks for updates on focus and every 12 seconds while open. There is no external delivery service. Closed tickets and the original score are retained. Audit events share the transaction with each saved change. The log is application history, not a tamper-proof archive.

Sessions use random 256-bit tokens, SHA-256 digests in storage, eight-hour expiry, HttpOnly and SameSite Strict cookies. Protected mode adds Secure. Password hashing uses salted scrypt. Requests that change data require a custom same-origin header and the service grants no cross-origin permissions. Access changes delete the affected sessions. An in-process limiter reserves up to 12 attempts per peer address per minute and releases successful attempts. Proxy-level controls are needed across processes.

## API guide

See /openapi.json for generated request schemas. Use application/json and X-BFI set to 1 on all POST requests. Keep the session cookie from login. Currency values are integer paise. Use the numeric event ID returned by the API. The display code TX-xxxxx adds 48000 to this ID.

| Method and route | Permission and purpose |
|---|---|
| GET /api/health, GET /api/session | Readiness and current identity |
| POST /api/login, POST /api/logout | Supply portal (user, employee, manager or admin), username and password for login. Send {} for logout |
| GET /api/events | Scoped list. Customers receive only their own payments with Approved, Pending review or Declined status. The recorded numeric score is included. Risk bands, triggers and internal evidence stay with staff |
| GET /api/concerns | Tickets in the signed-in user’s scope. The score comes from the linked event, with null for non-payment tickets |
| POST /api/events | Analyst only. Include a UUID in Idempotency-Key. Save a scored event |
| POST /api/imports | Employee only. Preview or confirm a synthetic batch. File amounts are rupees. |
| GET /api/project.zip | Administrator only in a demo configured with BFI_DOWNLOAD |
| GET /api/events/{id} | Staff evidence and history |
| POST /api/events/{id}/recheck | Staff replay of stored inputs and activity with the current engine. No ledger, score or case changes |
| GET /api/demo/{portal} | Demo mode only. Public sample credentials for the selected portal. Protected mode returns 404. |
| POST /api/cases/{id} | Analyst submits action Review, Escalate, Cleared or Fraud and a note |
| GET /api/notifications | Customer's in-app notices |
| POST /api/notifications/{id}/read | Customer marks own notice read using its notice ID |
| POST /api/events/{id}/appeal | Customer submits only authorized=true for their own declined payment |
| POST /api/tickets/{ticket_id}/resolve | Assigned review team submits outcome Cleared or Fraud with a reason |
| GET /api/profiles | Staff customer profiles |
| GET /api/reviews/completed | Manager only. One row per completed manager ticket, including previous decisions on appealed transfers |
| POST /api/events/{id}/workflow/retry | Assigned reviewer team only. Retry the latest failed agent run. Conflict if already running or successful |
| GET /api/evaluation | Bank manager only. Five synthetic evaluation runs, scenario counts and threshold comparisons |
| GET /api/burst/example | Staff only. Read-only ₹15,000 worked example using an isolated history |
| POST /api/burst | Staff supplies account and amounts, an array of 1–100 integer paise values |
| GET /api/audit, GET /api/users | Administrator |
| POST /api/users/{name} | Administrator supplies active as a boolean for another user |

Example takeover body for POST /api/events

```json
{"account":"A000","amount":7500000,"hour":3,"device":"D999","country":"US","ip":"192.0.2.202","recipient":"R999"}
```

Expected final score 95. Errors use 401 for missing identity, 403 for denied access, 404 for unavailable records, 409 for conflicts, 422 for validation and 429 for throttling.

## Batch ingestion

The React client decodes a UTF-8 file and sends a JSON envelope with format (csv or json) and content. In strict mode, ingestion.py rejects unexpected fields, duplicate column names, invalid accounts and amounts with excessive precision. It converts rupees to integer paise. The preview returns rows and a confirmation digest covering the employee, normalized data, pre-event histories and computed results. The confirmation request adds that digest to the original envelope. The service parses and scores again, rejects stale previews and commits the ready rows, case records, deduplication key and audit entries under a single write lock. A normalized batch fingerprint blocks repeat imports. The ledger uses one ingestion timestamp and record order. Filenames and raw files are not stored. No file content executes.

## Risk assessment display

The gauge displays the original final risk index including escalation floors. ML anomaly and network use separate diagnostic values. Archived assessments read those values from the original A and N fields. The channel is optional synthetic metadata and has no impact on risk. Beneficiary familiarity uses the recipient comparison already recorded in the contextual analysis.

Customer baseline statistics use the same amounts as the median. The 95th percentile uses the nearest rank, rounding 0.95 times the sample size up to the next whole rank. A reference profile uses 60 prior synthetic amounts. For earlier records, the service reconstructs eligible amounts from earlier ledger entries and audit actions. It only supplies the additional statistics if the sample size, source, median and activity rates match the saved baseline. New evidence snapshots include the percentile directly.

The quality label describes personal history coverage only. A reference baseline gives Limited. A personal baseline with 8–29 eligible payments yields Moderate and 30 or more yields Strong. Both personal categories require at least three days. These labels are descriptive design choices and do not change scoring. Confidence is displayed as Uncalibrated because no probability calibration has been validated.

## Stage 2.11 · Shared transfers and import previews

A customer session calls GET /api/payees for active synthetic recipients and POST /api/transfers with a UUID Idempotency-Key, X-BFI header set to 1 and JSON fields payee, amount (integer paise) and channel. Each transfer creates a single scored event and a recipient link in the transfers table within one SQLite write transaction. GET /api/events and the statement query project that event to each party. The sender remains the owner of its case and appeals. The receiving account can see direction, sender name, payment status, amount, time, channel, score and reference. No second debit enters behavioural history.

The import page sends adaptive=true to POST /api/imports. The adapter keeps original values for preview and emits validated scoring inputs. The import confirmation binds the normalized payments, underlying activity, results, actor and submitted source options. See [PAYMENTS.md](PAYMENTS.md) for input boundaries and test coverage.
