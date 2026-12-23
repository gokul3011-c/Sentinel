# Stage 2.10 · Component verification

This release changes the frontend and browser tests. The scoring rules, authorization, database and agent execution are unchanged. Tests used synthetic data only on Linux, Python 3.12.14 and Chromium 156.0.8078.79. The viewport checks simulate screen sizes in Chromium. They do not cover physical devices, Windows, Safari, Firefox, assistive technology or a public deployment.

| Component | Checks and observed result |
|---|---|
| Staff bell | Passed for employee, manager and administrator. The active cases view aligned the amount, risk level and score. Team activity opened separately. A payment opened from the first view. The manager session used dark mode. |
| Customer bell | Passed. Payment notices and security or ticket updates opened separately. Opening a payment showed the customer view, without the staff investigation. |
| Panel navigation | Passed. Enter selected either category, the pressed state followed selection and Escape closed the dialog. At widths 320, 375, 600, 621, 768 and 1440 px, no horizontal overflow or overlapping row elements appeared in the two views of each portal. That covers 48 combinations. |
| Investigation | Passed. Five main steps showed receipt, checks, assessment, review and status. Five individual findings remained inside Agent details. The two cards started at the same height on desktop. Customer and administrator views had no staff flow. |
| Follow-up | Passed. On an isolated copy, setting a resolved concern to Investigating on a completed transaction produced six nodes. Restoring Resolved returned the same open view to five. This fixture tests the display and polling independently of the ticket creation path. |
| Failed check | Passed. A controlled Network Intelligence failure during the TX-48756 appeal exposed the failed agent and retry. The reviewer draft survived retry. Five findings completed. Employee approval changed the customer status and preserved the original 85/100 score. |
| Transaction headers | Passed. Measured computed size and weight against the largest visible text in a sample row at 741, 768, 1024, 1280 and 1440 px for each portal. All 20 measurements showed larger headers at weight 750 and zero heading overflow. Staff headings were 15 or 16 px over 12 or 13 px data. Customer headings were 16 px over 15 px data. At 740 px or narrower, each card pairs values with bold labels. |
| Regression | Passed. All 73 Python tests, the production web build, Ruff and both Playwright scripts passed. Checks included role boundaries, employee handoff, manager decision, payment reports, retrieval of recent activity, security preferences, statements, dashboards and administrator actions. |

The first browser runs caught a sticky checklist that lost alignment while scrolling and cramped customer headers at 741 px. The cards now share a fixed starting line. The tablet grid reserves enough room for Transaction and Payment channel. All affected checks passed on rerun.

## Reproduce the main suites

Use the environment described in the root README. From platform, run the following. The two browser scripts start temporary local services. The additional measurements and failure exercises above used disposable copies of synthetic demo records. Those databases are excluded from the download.

```sh
python -m unittest discover -s tests -v
npm --prefix web ci
npm --prefix web run build
python browser_check.py
python journey_check.py
```
