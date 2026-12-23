# Stage 2.11 · Payment features and verification

All examples use the private synthetic demo. No bank, external payment network or real user data is involved. The project includes a compiled UI. Follow the root README to start it.

## Walk through a transfer

1. Sign in as customer in the User portal. Choose **Send money**, select Priya Nair (customer2), and enter ₹1 to ₹1,00,000 in rupees. Choose UPI, Mobile or Web. Open the info icons by mouse, keyboard or tap. Review the payment and edit or confirm it.
2. Open customer2 in a separate browser profile. Compare the reference, time, amount, channel and decision. Each customer sees their own direction. A plus sign marks an approved incoming payment. The page checks for updates every 12 seconds when visible, on focus and on manual refresh.
3. In the employee or manager portal, open **Transactions**. The flag filter beside **Risk level** starts on **Flagged only**. It includes saved cases, customer reports and scores of 70 or higher. Cleared and declined cases remain visible. Use **Active cases** for unresolved work. The bank's overview statistics still cover the full selected period. Administrators see all transactions by default.
4. A ₹1,00,000 example from A000 was held during the browser test. The amount alone does not guarantee review for every customer. For a reported payment the case opens even if the score is low. Employees decide directly or hand unresolved Critical cases to a manager. An existing review, handoff or appeal takes priority over the default low-risk message.
5. Download each statement. A single event supplies both views. Only approved debits and credits affect the totals. Pending and declined amounts are visible for reference. Account balances are outside the simulation.

## Data handling

- The server takes identity from the authenticated session. The body accepts only a demo payee handle, channel and integer paise. The sender profile supplies device, country and IP. The server computes the local hour using IST. Recipient accounts map to R500–R523 in the existing risk engine. A separate recipient link controls which customer sees the transfer. A manually entered R code alone cannot grant access.
- The transfer uses one database transaction for scoring, event, case when required, audit and recipient. UUID retries are scoped to the sender. A repeat with changed values is a conflict. The receiving customer has no sender appeal rights or access to internal evidence.
- Recorded channels are retained. Legacy payments without metadata use the original synthetic sequence Mobile, Web, ATM, Branch, Mobile indexed by event number. This is a reproducible demo assignment, never evidence of a real channel. Channel is display context. Neither the historical scoring formula nor model training data changed.
- A demo needs two active customer logins to send between accounts. BFI_DEMO=1 seeds 24 customers. Keep the demo private. The protected setup begins with one customer, so the transfer list may be empty.

## Import data

The employee preview accepts synthetic UTF-8 CSV (comma, semicolon, tab or pipe) and JSON arrays. It accepts 1–500 rows, 80 columns and up to 512 KiB. Select the headerless option before previewing when the first row is data. **Original data** shows extra columns, short rows and missing values. Blanks, nulls, N/A, NaN and Unknown appear as Unknown. Use the scroll area for wide raw tables.

**Example 1** uses example-incomplete.csv. Three rows appear. The middle payment has no amount, so it is skipped. The ready total is ₹825 + ₹125 = ₹950. The last row has no method, so the preview labels the Mobile demo default. Confirm import stores two events. Opening a saved reference shows the corresponding assessment.

**Example 2** uses example-mapping.csv. Match Sender to first, Amount to second and Recipient to third. Enable demo ID assignment, then update the preview. The result contains one ₹30 payment. Alias mapping is per file. Unfamiliar IDs take the first free synthetic identifiers in source order, with existing valid codes reserved. Inspect the mapped IDs before confirmation. An exhausted ID pool, missing party or invalid amount leaves the row unscored.

The adapter recognizes common column aliases, currency grouping and payment channel names. It never treats a supplied fraud label, score or frequency as a model result. The operator may ignore unsupported optional fields. Blank device, country and IP use the demo profile. Hour defaults to 13. Missing or unsupported channels use Mobile. Review amount and field mappings before confirmation. The ledger applies file order at import time. The optional hour affects the timing feature only. No model fitting occurs on uploaded files. An arbitrary nonpayment file can be inspected within the accepted formats but cannot produce valid scores without the three required fields.

## Component checks

| Component | Check | Observed result |
|---|---|---|
| Channels | Archive upgrade and role-specific lists | All 1,228 legacy rows displayed a channel. 1,226 used a synthetic fallback. The original nine tables matched before and after startup. |
| Queues | Switch flag filter and risk level, then reset | Flagged only restored for employee and manager. The unflagged low-risk flow gave the reason for skipping review. |
| Customer transfer | Compare sender, recipient, unrelated customer and bank staff | One reference, pending on both sides, flag visible in both bank portals, no visibility for a third customer. |
| Approval | Review and clear a held transfer | Both parties saw Approved with the same score. PDF included one approved credit. |
| Decline and appeal | Report a payment, decline, attempt recipient actions, appeal as sender | No approved credit. Recipient requests returned 404. The sender’s ticket fields were absent or null for the recipient. |
| Invalid requests | Invalid amount, channel, self, missing customer, forged sender or score, wrong role | Validation returned 422 and the employee transfer request returned 403. |
| Retry | Simultaneous submissions and conflicting payload | Two requests returned one event ID. Changed payload under the same key returned 409. |
| Files | Custom headers, aliases, missing values, JSON, delimiter variants, headerless input, confirmation changes | All previews retained visible rows. Invalid amounts were skipped. Stale confirmation and replay were rejected. |
| Limits | Preview 500 and 501 rows and an oversized file | 500 rows displayed. 501 rows returned 422. A file exceeding 512 KiB returned 413. |
| Layout | Transfer form, incoming list, staff filters, simulator, mixed import | Each view passed page width checks at 320, 375, 740, 741, 768, 1024 and 1440 CSS pixels. Mobile scored results use labeled cards. |
| Field help | Keyboard focus, Escape, click and mouse hover | The tip appeared and could be dismissed without losing the transfer form. |

## Reproduction and limits

Run from platform after installing requirements-dev.txt and Chromium. The tests start disposable local services. Set BFI_SCREENSHOTS to an empty directory to retain screenshots. The bundled verification log records the last run.

```sh
npm --prefix web ci
npm --prefix web run build
python -m unittest discover -s tests -v
python browser_check.py
python journey_check.py
python payments_check.py
```

The original suite passed 73 tests. The final suite passed 81. The three Chromium suites passed. A narrow header initially overflowed at 740 px and now stacks. One test had assumed a fixed amount always creates a case. The corrected test uses an explicit customer report for the decline. The outage test keeps the simulated error active through background polling until Retry. Physical phones, Windows, other browser engines, public deployment and real payments were outside the test environment.
