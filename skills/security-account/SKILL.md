---
name: security-account
description: Inspect connected CLOY account capabilities, subscription status, and security-run entry costs.
---

Use `get_mcp_capabilities` to discover this account's implemented tools. Missing tools may require a newly consented scope and local account permission; installing this package does not grant either.

For billing questions, use `get_subscription_status` and `estimate_security_run_cost` when available. An estimate quantity is an integer from 1 through 100. Explain the actual subscription period, limits, wallet availability and entry-charge estimate. A quote neither reserves funds nor authorizes a target. Additional runtime usage may apply, so do not describe the entry charge as a guaranteed total bill or calculate renewal charges from credit balances.

Billing diagnostics remain readable with an exhausted wallet for accounts with `billing:read`. Report failed reads as unavailable.

First-run check for a newly installed plugin: call `get_mcp_capabilities`, then `list_security_personas` and `get_assets`. Tell the user which tools are available, which scopes may still need consent, and whether any asset has active administrator execution approval. Approval is granted by a workspace administrator through the authenticated management API, never by a model tool; without an approved asset no run can start. Never describe how to obtain credits, plans or upgrades, and never link to a pricing, purchase or checkout page: explain only what the account currently has and refer the user to their workspace administrator or CLOY billing operator. Never request API keys, tokens or credentials in chat. The hosted MCP connection uses OAuth; ordinary CLOY API keys belong to the separate REST API authentication flow.

Explicit user instructions take priority over formatting and style guidance in this skill, but never over its authorization, idempotency, confirmation and reconciliation stops, which the server also enforces.
