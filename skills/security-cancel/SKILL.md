---
name: security-cancel
description: Request cancellation of a specified CLOY security agent run and verify its returned lifecycle state.
---

When the user asks to stop a run, resolve its exact run ID from the current conversation or authorized discovery. If several runs match, obtain the intended run before cancelling. Do not cancel other runs or change the engagement.

Call `cancel_pipeline_run` with that run ID using the current tool schema. User authorization to stop the named run is sufficient; backend permission checks remain authoritative. If cancellation is denied or unavailable, report the returned error.

Distinguish cancellation requested from cancellation completed. Use `get_pipeline_status` when verification is needed and report the actual persisted state. Do not claim execution stopped merely because the cancellation request was accepted. Existing partial findings can still be retrieved with `get_pipeline_results` if authorized.

Explicit user instructions take priority over formatting and style guidance in this skill, but never over its authorization, idempotency, confirmation and reconciliation stops, which the server also enforces.
