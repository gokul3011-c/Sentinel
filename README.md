# Sentinel · Behavioral Fraud Intelligence

Virtusa Jatayu Season 6, Stage 2 · Team War Lords

The demo explains why a series of ordinary-looking payments can merit investigation. Start with A000, compare a normal ₹1,700 payment with 23 within an hour, and open an alert to see the evidence. All records are synthetic. No money moves.

The uploaded ten-slide V3.1 presentation is the original reference. Stage 2.6 uses the subsequent six-factor scoring specification. This is an independent implementation of its published rules and an extension of its proposed workflow. The original Streamlit source, model, data and tests were unavailable. See [intake audit](docs/AUDIT.md), [implementation plan](docs/PLAN.md) and [architecture](platform/docs/ARCHITECTURE.md).

## Stage 2.11 · Customer transfers, bank filters and flexible imports

Sign in as **customer**, choose **Send money**, select **Priya Nair · customer2**, enter an INR amount and choose a channel. Review the details before confirming. Open another browser profile as **customer2** to see the same reference under incoming payments. The amount range for this simulation is ₹1 to ₹1,00,000. A pending or declined transfer contributes no credit to the statement.

Staff transaction lists open on **Flagged only** for employees and managers. Choose **All transactions** or **Unflagged only** beside **Risk level** to investigate other payments. Cases include customer reports regardless of score. The manager's aggregate model and volume metrics still use their full populations. Use the information icons by the fields for input guidance.

See the [feature guide and test record](platform/docs/PAYMENTS.md) for limits, field mapping, security checks and reproducible examples.

## Stage 2.10 · Notifications and transaction review

Open the bell to switch between **Active cases** and **Team activity** in staff portals or **Payments** and **Security & tickets** in the customer portal. Transaction headings are larger and bolder than the rows. On phones, each value has its own label.

Employees and managers see five steps in **Risk score**. Expand **Agent details** for individual findings. A sixth step appears only when a completed decision has an open follow-up. See the [component test report](platform/docs/UI-2.10.md).

## Stage 2.9 · Investigation progress

Open a payment as an employee or manager. In **Risk score**, scroll to **Investigation progress**. The checklist and risk contributions share a row on wide screens and stack on small screens. Expand **Agent details** to read the evidence. Customer reports and appeals start a fresh, read-only run of all five agents. A failed run can be retried by the responsible team. The original score remains authoritative.

**Manager review** shows pending Critical handoffs and appeals alongside completed decisions. Use **Completed** to see the reviewer, outcome, ticket and decision time. A fresh demo has no human decisions until you complete a review. The customer table has a separate **Payment channel** column. Stage 2.11 assigns missing archived channels using the original demo seed cycle. See [workflow verification](platform/docs/WORKFLOW.md).

## Stage 2.8 · Reviewing payments

All four portals show the recorded **Risk score** separately from the payment decision. Staff tables also show **Risk level**. Customers can see the 0–100 review priority for their own payments. A high score can remain after a reviewer approves a payment. The status column shows the latest decision.

Customer navigation appears on the left above 740 pixels and at the bottom of smaller screens. Requests taking longer than 180 milliseconds show progress on the relevant button. The interface respects reduced motion and keeps existing results visible during refresh. See the [component test report](platform/docs/UI-UPDATE.md).

## Stage 2.7 · Customer support and investigation

See the [release and test report](platform/docs/RELEASE.md) for scope, evidence and limits. The reference policy remains Stage 2.6. The challenger is evaluated offline only.

* **Transactions** opens by default. Filter payments, choose a recipient to open details, report an unfamiliar payment or download a statement. Statement dates use IST and cover the entire selected period regardless of list filters.
* **My Tickets** shows your reports, security requests and appeals. When the bank requests more information, reply with synthetic text. You can add a UTF-8 .txt file up to 8 KiB. Never include passwords, PINs or authentication codes.
* **Security Centre** lists signed-in browsers, recent sign-ins and alerts. Use two separate browser profiles to test session revocation. **Profile** saves a preferred name and compact layout. Password changes require protected mode.
* **Customer tickets** is the staff inbox. Open a payment report, select **Open investigation**, then **Start review**. Return to the ticket to send a customer-visible update. The customer can reply after **Awaiting Information**. Resolve financial decisions from the case or manager queue. For a security ticket, select **Escalated** to hand control to the manager.
* **Evidence** on a case contains searchable investigation reports. Select a saved version, expand a plan to inspect its rationale and evidence, or export the report PDF. Recommendations never move money.
* **Model evaluation** is restricted to the bank manager. The first tiles use the original benchmark. The offline comparison uses the same separate holdout for both models. The slider previews validation data only.

## Start the demo

Extract the archive first. The compiled frontend is included. Python 3.12 and pip are sufficient for the packaged app. Run commands from the extracted folder containing this README. The first launch creates the schema, hashes credentials, fits the model and seeds synthetic events.

### Windows PowerShell

```powershell
Set-Location platform
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:BFI_DEMO = "1"
.\.venv\Scripts\python.exe -m uvicorn api:app --host 127.0.0.1 --port 3000
```

### Linux or macOS

```sh
cd platform
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
BFI_DEMO=1 .venv/bin/python -m uvicorn api:app --host 127.0.0.1 --port 3000
```

Visit http://127.0.0.1:3000 and check http://127.0.0.1:3000/api/health for a status of ok. Use Ctrl+C to stop. If port 3000 is busy, change the port and visit the matching URL. Use localhost or HTTPS for browser cryptography.

### Docker alternative

From platform, run `docker compose up --build`. This starts a loopback-only demo and preserves data in a named volume. Run `docker compose down` to stop. The Dockerfile also supports a protected single-instance deployment described below.

## Accounts for local demonstration

Choose a portal and select a demo account to fill in the form, then click **Sign in**. These passwords appear on the login page only with BFI_DEMO=1. All demo roles are intentionally accessible to anyone who can reach the demo. Keep it private. The moon or sun button changes the theme and remembers it in this browser.

| Login path | Username | Local password | Access |
|---|---|---|---|
| /login/manager | manager | Manage!Demo64 | Risk overview, evaluation and final decisions on Critical escalations and Critical appeals |
| /login/employee | analyst | Review!Demo73 | Import or simulate payments and investigate cases |
| /login/employee | analyst2 | Review!Demo84 | Same rights with independent case ownership |
| /login/employee | analyst3 | Review!Demo95 | Same rights with independent case ownership |
| /login/user | customer | View!Demo52 | Manage A000 payments, reports and security settings |
| /login/user | customer2 | View!Demo63 | Manage A001 payments, reports and security settings |
| /login/user | customer3 | View!Demo74 | Manage A002 payments, reports and security settings |
| /login/admin | admin | Audit!Demo48 | Manage access, inspect transactions, audit actions and download a configured bundle |

## Escalations and customer appeals

Employees can decide cases at all risk levels. Only unresolved Critical cases can be handed off. Appeals on Critical declines go to the manager. All other payment appeals stay with the employee team. The administrator manages access and cannot decide a payment. Use separate browser profiles for simultaneous roles or sign out between steps. Demo mode provides a customer login for each of the 24 accounts under **Choose a demo account**.

1. As **analyst**, open **Cases**, choose an open Critical transaction and select **Start review**. Inspect its evidence, enter a reason and decide the case. If you cannot verify the payment, choose **Send to manager**. Confirm the escalation. Employees can still view the case, but only the manager can decide it.
2. As **manager**, open **Manager review**. Select the ticket, review the employee's note and transaction evidence, record a reason and confirm **Approve payment** or **Mark as fraud**.
3. When an employee or manager marks a transaction as fraud, the account holder gets an in-app notification. As the corresponding customer, open **View payment** or **I made this payment** on the declined row. Leave an unrecognized payment declined. For an authorized payment, check the confirmation and choose **Send approval ticket**. Do not enter real details.
4. The transaction stays declined until a reviewer decides. As **manager**, use **Manager review** for Critical appeals. As **analyst**, use **Customer tickets** and **Open investigation** for other appeals. Employees can also inspect a manager appeal in read-only mode. Verify the evidence, give a reason and choose **Approve payment** or **Uphold decline**. The customer sees the result in the inbox and next to the transaction. The original decision and risk evidence remain in the history.

Each declined payment permits one appeal, including a decline following an employee escalation. Notifications appear inside the app only. No email, SMS or bank transfers are sent.

## Employee imports

Open **Import data**. Download either sample file, choose it, then select **Preview file**. Check the risk reasons and select **Confirm import**. Inspect a saved payment using its transaction ID. Records enter the demo ledger together at confirmation time in file order, so repeated payments can cause a burst. This feature is for a new group of synthetic payments. It does not reconstruct historical transaction dates.

The employee preview accepts UTF-8 CSV with or without headings and JSON arrays of objects, up to 500 rows, 80 columns and 512 KiB. Use comma, semicolon, tab or pipe delimiters. Select **Map columns & demo IDs** for unfamiliar headers. The **Original data** table keeps extra fields and displays missing values as **Unknown**. Only ready rows contribute to the amount and flag totals. A new preview is required after changing a mapping.

Each scored row needs an account (A000–A023), a positive INR amount with up to two decimals and a recipient (R000–R999). Use optional file-local aliases to map nonstandard IDs to demo accounts. Verify those assignments before confirming. Optional fields include device (D000–D999), country (IN, US, GB, SG, AE, DE, AU, CA), IP (192.0.2.1–254), channel and local hour (0–23). Missing context uses the account profile, 13:00 and Mobile. Unmapped scores or labels are ignored. A different account history may require a new preview. Identical normalized batches are blocked across employees. The strict API remains available for older integrations.

## What changes the risk score

Open a transaction as a bank employee or manager. **Risk score** opens first. The semicircle shows the recorded 0–100 risk index, with color and text for the risk band. The transfer panel shows the synthetic sender, recipient, payment channel, device and IP. **Re-run investigation** executes the engine on the saved inputs without changing the original decision. The case link shows the history. Switch to **Evidence** for the five agents’ findings.

Open **Customers** as a bank employee. Select an account to see payments over 30 days, typical amounts, hourly activity and earlier flags. Select a transaction for the evidence captured at scoring time. **Risk score** shows the points contributed by each factor and every rule that imposed a minimum score.

The Stage 2.6 policy scores each factor from 0 to 100. It multiplies the result by the weights below, adds the contributions and applies the highest relevant escalation minimum.

| Factor | Weight | What it compares |
|---|---:|---|
| Transaction frequency | 25% | Seconds since the preceding payment and typical spacing |
| Historical amount deviation | 20% | Current amount and median transfer |
| Transaction count deviation | 20% | Rolling hourly and daily counts with typical active periods |
| Cumulative spending | 15% | Rolling hourly total and typical hourly spending |
| Beneficiary behaviour | 10% | Recipient against the primary payee and trusted history |
| Unusual transaction time | 10% | Local hour against the customer's usual four-hour periods |

Open **Burst analysis → ₹15,000 risk example** to see a 98-point Critical transfer. The engine calculates this from 20 trusted payments over 10 days and 22 payments preceding the target. It uses the same calculation as a real-time simulation and stores nothing. The six contributions are 25, 20, 20, 15, 10 and 8 points.

New simulations and file imports save the six factors, evidence and rule version. On an older payment, **Compare six-factor score** computes a separate comparison using only the history available when the event was recorded. Past scores, statuses, decisions and audit entries are preserved. Isolation Forest and NetworkX remain visible as supporting evidence. Device and location changes and synthetic watchlist matches can still trigger escalation. The six weights are provisional and require validation beyond this demonstration.

An account that usually makes two payments per hour reaches the burst rule at ten payments in an hour, even when the amounts vary. Ten payments spread over several days would not meet that rule. A burst raises risk to at least 75. Review starts at 70. A bank employee reviews the case and may escalate an unresolved case only at 90 or above. The score measures risk on a 0–100 scale. It cannot establish fraud. See the [full calculation](platform/docs/ARCHITECTURE.md) for thresholds and exclusions.

## Stage demonstration

1. Open **Simulate transaction** as the analyst. Run the normal A000 purchase and inspect the five evidence entries. Change the scenario to **Account takeover** to see ₹75,000 at 03:00, the escalation floors and the final Critical score of 95.
2. Choose **Start review**, record a synthetic reason, select a disposition and confirm. Open **History** and refresh to verify persistence. No disposition is automatic.
3. Open **Burst analysis**. Compare ₹3,400 per usual hour with ₹39,100 for 23 payments. The tenth transfer reaches High. Try **Varying amounts** and run the calculation again. Burst analysis is a separate sandbox.
4. Open **Network intelligence** and select the recipient for a linked case. Shared recipients are context. Use **View investigation** for evidence.
5. Sign in as **customer**. Check the transaction ID and approval status. An unflagged or cleared payment is Approved, an open investigation is Pending review and confirmed fraud is Declined. These are simulated statuses. Customers can appeal their own fraud declines. They cannot submit payments or access the internal evidence or agent checklist.
6. Sign in as **manager**. Select a time cell in **Overview** for exact counts, then explore **Model evaluation**. The threshold comparison is hypothetical and does not change the case policy. The evaluation uses generated cases, independent of file imports.
7. The administrator can review the import and human decisions in **Audit log**. Disabling another account revokes its sessions.

## Build and verify

From platform, use the virtual environment Python in place of `python` below. For frontend changes, use Node 22.12+ or 24 and npm, then restart the API after building. Node is unnecessary when running the supplied dist files unchanged.

```sh
npm --prefix web ci
npm --prefix web run build
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
python engine.py
python -m playwright install chromium
python browser_check.py
python journey_check.py
python payments_check.py
```

Each browser script starts its own disposable service and database. Optionally set BFI_SCREENSHOTS to an existing directory for screenshots. Run python research.py from platform to rebuild the offline experiment and restart the app to import the new results. The script saves a local model in data/research and replaces docs/candidate.json. The app reads only the JSON. It uses system Chromium or Chrome if found. Set BFI_CHROME to a browser executable to override. On minimal Linux installations, Playwright may also need operating system browser dependencies. See [verification notes](platform/docs/VERIFICATION.md).

## Deployment and storage

For synthetic demonstrations only. Keep demo mode private. For a protected evaluation, use a new persistent database, one process behind HTTPS, and the Dockerfile with BFI_DEMO=0. Set BFI_MANAGER_PASSWORD, BFI_ANALYST_PASSWORD, BFI_ADMIN_PASSWORD and BFI_CUSTOMER_PASSWORD to distinct random secrets of at least 16 characters using your deployment's secret manager. Set BFI_DB to a writable persistent path. The container listens on PORT, default 3000, and runs as UID 10001. Mount a volume writable by that user at /app/data. Forward the site and API under the same HTTPS origin. Set request size limits and enforce rate limits at the proxy. Check /api/health and sign in before switching traffic. Never use the demo Compose settings for a public deployment.

The .env.example file documents process variables. The application does not load a .env file automatically. Credentials are set on first initialization. Changing environment variables does not rotate stored hashes. The demo and protected modes refuse to share a database. The optional BFI_DOWNLOAD variable is only for a pre-inspected source ZIP in an isolated demo. When configured, only an administrator sees **Download project**. Leave it unset normally.

SQLite defaults to platform/data/sentinel.db. When upgrading, start with a backup copy of the existing database and point BFI_DB to the copy. Upgrading pre-manager schemas extends the role constraint, signs existing sessions out and adds the manager. A 2.6 upgrade keeps existing records and backfills appeal timelines and current case snapshots. Extra test users are created only in demo mode. Protected upgrades require a new unique BFI_MANAGER_PASSWORD. Use a different BFI_DB path for a clean demo without deleting the old database. For backup, stop writes and use SQLite's backup API or copy the stopped data directory including any WAL files. Restore to a separate path, check integrity and event counts, and point the prior build at the compatible restored copy to roll back. Keep the previous database until verified.

This is a competition prototype. Production use requires identity integration, secret rotation, independent security and model validation, governance, durable audit retention, observability, pagination and a reviewed multi-user storage design. Do not enter real banking details or customer identifiers.
