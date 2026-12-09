---
name: security-data
description: Read the user's data security and data residency posture in CLOY, including exposure, label coverage, lineage, classified traffic, ledger status and usage. Read-only.
---

When the user asks about data exposure, data labels, where data is stored, data lineage or classified traffic, answer from read calls only. These tools change nothing.

Use `get_data_security_posture` for the overall data security view and `get_data_security_journey` for how the workspace's data security programme has progressed. Use `get_data_exposure_summary` for exposed data findings, `get_data_label_coverage` for how much data carries a classification label, and `list_classified_traffic` for traffic that has been classified. Use `get_data_lineage_trace` to follow where one named data item came from and went; obtain the item identifier from the user or from an earlier read call, never invent it.

Use `get_data_activity_ledger_status` and `get_data_ledger_verification` when the user asks whether the activity ledger is intact; report exactly what the verification returned and say when it could not be completed. Use `get_data_security_usage` for metered usage and `get_residency_posture` for where data is held and whether that matches the workspace's residency settings.

Report what the tools return. If a tool is unavailable for the account, say so and name the tool; do not fill the gap with estimates. These results describe the user's own workspace only.

Explicit user instructions take priority over formatting and style guidance in this skill, but never over its authorization, idempotency, confirmation and reconciliation stops, which the server also enforces.
