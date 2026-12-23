# Stage 2.9 · Review workflow verification

All checks used synthetic data on Linux with Python 3.12.14 and Chromium 156.0.8078.79. The results cover this release, including regression checks on existing features. No real payments, external notifications, hosted deployment or performance benchmark were involved.

## Checks by component

| Component | Verification | Result |
|---|---|---|
| Payment routing | Exercise 0, 34.99, 35, 69.99, 70, 89.99, 90 and 100 on isolated case fixtures. Attempt referral, then attempt employee clearance. | Pass. Below 90 the server refused referral and permitted employee clearance. At 90 and above a handoff locked employee decisions. Employee fraud decisions remained available before referral. |
| Customer appeals | Attempt unauthorized, cross-account, duplicate and concurrent submissions. Reject a free-text message. Try direct ticket decisions by the wrong role. | Pass. One confirmation per eligible decline. Critical appeals went to the manager and other appeals to employees. Only the assigned team could resolve. |
| Behavioral Analysis | Interrupt the history tool stage. | Pass. Zero completed stages. |
| Transaction Monitoring | Interrupt model scoring. | Pass. Only the history check completed. |
| Network Intelligence | Pause the graph lookup, inspect it from a second session, fail it and retry. | Pass. Two stages completed before failure. Successful retry produced five findings and preserved the draft decision reason. |
| Investigation | Interrupt six-factor evaluation. | Pass. Three completed stages. |
| Decision Support | Interrupt recommendation generation. | Pass. Four completed stages. A successful replay matched the original output. |
| Staff workflow | Inspect progress in both employee and manager sessions. Expand findings, verify left/right alignment, then approve a Critical appeal while the employee keeps the payment open. | Pass. The employee observed the manager approval without reopening. Report status, team posting, decision and customer notification used saved records. |
| Manager review | Resolve an escalation and an appeal, filter completed decisions and reload. Check previous manager decisions on an upgraded copy. | Pass. The two older ticket outcomes, a decline and a later approval, both appeared. A new database starts with no human decisions. |
| Customer view | Match the new channel and risk score cells to the API. Check padding and text size. | Pass. Desktop row padding stayed at 16 px by 24 px and the row font grew from 14 to 15 px. Missing historical channels display Unknown. |
| Access boundaries | Open a manager appeal as an employee, attempt an update and check the admin and customer interfaces. | Pass. Employees could inspect the appeal. The server refused unauthorized updates. The workflow was absent for customers and admins. |
| TX-48756 | On a disposable copy, open the ₹6,800 decline, check the required checkbox, send the request, retry a failed check and approve as an employee. | Pass. No message field. Customer status became Approved on the test copy. The score stayed 85. |
| Database upgrade | Compare complete ordered rows before and after startup. Run SQLite integrity and foreign key checks. | Pass. The copy retained 1,226 events, 114 cases, 1,272 audit rows, 2 tickets, 3 notices, 1 concern, 3 updates and 124 report snapshots. |

## Reproduction

Run from platform with the development dependencies listed in the README.

```sh
python -m unittest discover -s tests -v
npm --prefix web ci
npm --prefix web run build
python browser_check.py
python journey_check.py
```

The 73 Python tests cover the API (23), customer support (10), engine (14), history (9), policy (10), research (4) and storage (3). The two browser scripts each use an isolated database. The layout checks covered 320, 375, 425, 740, 741, 768, 1024 and 1440 px. The additional upgrade check used a private copy of the previous demo. Existing decisions and TX-48756's decline are specific to that copy. For a fresh installation create a test decline and then an appeal.

During development two previous tests submitted the removed message field. They now check confirmation and reject free text. A browser selector assumed the role and read-only label were separate. Another check tried releasing an intercepted request before dispatch. Both tests now wait for the intended UI or network condition.

Open staff details refresh after 1.5 seconds while visible and after 350 ms while a run is observed in progress. A quick run can finish before the next refresh. Agent findings and elapsed times remain available. Team alerts indicate posting only. Manual decisions stay with human reviewers. Windows, other browser engines, public hosting, production load and banking integrations were outside this verification.
