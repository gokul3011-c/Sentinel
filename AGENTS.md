# Behavioral Fraud Intelligence · Team War Lords

Use synthetic records exclusively. Keep the Stage 2 platform under platform/. Treat incoming V3.1 files as the comparison baseline. Inspect the complete source, config, schema, tests and slides before adapting legacy behavior. Never migrate the original database in place. Retain Streamlit as the fallback until replay parity is documented.

Read the relevant project skills in .agents/skills. Before changing scoring, freeze history, timestamps, model seed and event IDs. Compare scores, reasons, thresholds, referrals and case counts on both sides of every boundary. Record intentional differences. Do not infer the original rules from this independent implementation.

Use integer paise, UTC event times and explicit actor scope. Derive identity from the server session. Keep scores, evidence and audit writes atomic. Agents may read synthetic evidence and recommend review. Only a named human reviewer may decide a case. Never transfer funds, collect customer data or log credentials.

Run python -m unittest discover -s tests -v from platform after each backend change. Run npm ci and npm run build in platform/web, then python browser_check.py from platform for UI changes. Exercise all four roles, keyboard controls and small screens. Keep generated databases, sessions, dependencies and secrets out of distributions. Report failed or unrun checks and the data behind every metric.
