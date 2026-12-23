# Sentinel 2.8 · Component test report

All 70 Python tests and both Chromium journeys passed on synthetic data. This release changes the presentation and visibility of recorded risk scores. The six-factor calculation, escalation limits and reviewer permissions are unchanged.

## Score visibility

- **Customer payments · Pass.** The recorded score has its own field between amount and approval status. The test matched the signed-in customer’s complete payment ID and score mapping to SQLite. A score of zero displays as zero. Internal reasons, evidence and model details remain restricted.
- **Staff tables · Pass.** The employee transaction, case and customer history lists, manager overview and administrator transactions showed separate risk level and score columns. For each sampled row, the displayed number matched the API record by transaction ID.
- **Imports and bursts · Pass.** A three-row CSV preview displayed three scores and preserved them on import. The JSON preview could be cancelled. The burst table separated the score and level. The worked example returned 98.
- **Tickets and decisions · Pass.** A payment report showed the same score in the employee list and detail. The manager’s appeal queue matched the customer’s score. Approving the appeal updated the decision while preserving the original score. Security-only tickets have no transaction and show a dash.

## Navigation and feedback

- **Customer navigation · Pass.** The four links align vertically on the left above 740 pixels and stay in a bottom bar on smaller screens. Browser checks covered 320, 375, 425, 740, 741, 768, 1024 and 1440 pixels. The checks verified page width, button bounds and the placement of payment scores. Screenshots were reviewed in light and dark mode.
- **Busy buttons · Pass.** Held requests for profile saving and refresh disabled the active button. The progress line and refresh icon had a 180 ms delay. The theme toggle stayed immediate. Reduced motion suppressed the spin. No request is artificially delayed in the app.
- **Refresh and recovery · Pass.** Refresh retained the current page and kept the existing ticket row in place. Initial load showed placeholders. A forced service error gave a safe retry message, then recovered. No browser exceptions were recorded in the final suites.

## How to repeat

Run from platform with the development dependencies and Chromium installed. Both browser scripts use temporary databases. Set BFI_SCREENSHOTS to an output directory to capture images.

```sh
python -m unittest discover -s tests -v
npm --prefix web ci
npm --prefix web run build
python browser_check.py
python journey_check.py
```

Testing used Linux, Python 3.12 and Chromium 156. The first extended checks assumed the wrong column order for staff customer history and measured a row while its entrance animation was active. The corrected checks use the staff headings and wait for the panel to settle before comparing positions. Native mobile devices, Windows, Safari, Firefox and a Render deployment were outside this run.
