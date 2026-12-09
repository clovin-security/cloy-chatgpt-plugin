---
name: security-workers
description: List CLOY workers in the user's workspace, inspect one worker's status and whether it can run, and read that worker's pending inbox messages.
---

When the user asks which workers exist, whether a worker can run, or what is waiting in a worker's inbox, use read calls only.

Call `list_workers` to see the workspace's workers; page with the limit and offset the tool schema defines. Call `get_worker` for one worker the user names or that you obtained from `list_workers`; report its status and whether the server says it is runnable, with the skip reason when it is not. Call `read_worker_inbox` for one worker to see pending messages; reading does not acknowledge them.

Identifiers that do not belong to the user's workspace return not found. Report that plainly; do not guess identifiers or probe for other workspaces. Configuration, credentials and secrets are never returned, so never claim to have seen them.

Starting a worker, acknowledging an inbox message and provisioning a channel thread change CLOY records and are covered by the confirmed-change skill. Do not call `invoke_worker`, `ack_worker_inbox` or `provision_channel_thread` from this skill.

Explicit user instructions take priority over formatting and style guidance in this skill, but never over its authorization, idempotency, confirmation and reconciliation stops, which the server also enforces.
