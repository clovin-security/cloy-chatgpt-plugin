# CLOY Security plugin for ChatGPT and Codex

**Source repository:** this repo is the public source of the CLOY Security plugin for ChatGPT and Codex. Build the upload archive with `python3 scripts/package_plugin.py build`; the plugin connects to `https://mcp.clovinsec.com/api/v1/mcp` over OAuth and needs a CLOY account. MIT licensed.

Portable plugin for the hosted CLOY MCP integration, checked against the OpenAI plugin documentation and the MCP specification on 6 November 2026. It is an [Agent Plugins](https://agent-plugins.org/specification) 1.0.0 package: root `plugin.json`, `mcp.json` and `skills/`, with OpenAI listing and review metadata under `extensions.com.openai`. It is not an `ai-plugin.json` manifest, a GPT action or a legacy connector. Agent execution stays in the backend pipeline; this package holds workflow skills and a Streamable HTTP connection. It needs a deployed API and a configured OAuth issuer. The configured production hostname follows the existing integrations, but this package does not establish that the endpoint is deployed.

| Item | Value |
|---|---|
| Plugin | `cloy-security` 1.0.0 (see `CHANGELOG.md`) |
| MCP endpoint | `https://mcp.clovinsec.com/api/v1/mcp`, Streamable HTTP, no headers or credentials in the package |
| MCP protocol | Server accepts the legacy 2025 handshake (2025-03-26, 2025-06-18, 2025-11-25) and the stateless 2026-07-28 revision (`server/discover`, no sessions), which is the current MCP revision |
| Tools | 135 hosted tools, every one with explicit `readOnlyHint`, `destructiveHint` and `openWorldHint`, an output schema and per-tool OAuth scopes |
| Skills | `security-run`, `security-results`, `security-cancel`, `security-account` (also the onboarding skill), `security-monitoring`, `security-posture`, `security-changes`, `security-data`, `security-workers`, `security-resilience`, `security-context`, `services-delivery` (12 in total) |

## Build and validate

From this directory, install the Python validation dependencies from `requirements.txt` first. Validation uses the vendored published schemas offline and parses complete skill frontmatter. Host-side OpenAI validation and registered-connection checks remain required.

```sh
npm run validate
npm test
npm run build
```

The release is `dist/cloy-security-1.0.0.zip` with a SHA-256 checksum; earlier zips stay in `dist/`. For a different public API host:

```sh
CLOY_MCP_PUBLIC_URL=https://your-api-host/api/v1/mcp npm run build
```

The builder updates the connection in the archive, keeps source configuration unchanged, and includes only the manifest, MCP connection, README, the eight skills and the listing icon. It rejects symlinked members and omits unvalidated extra skills. It does not package environment files, credentials, scripts, tests, `SUBMISSION.md` or `CHANGELOG.md`.

Validation covers the published portable schemas; the OpenAI directory limits for the `interface` listing fields, icons and category; the review test cases and publication notes (five positive and three negative cases naming real tools, no credentials); the endpoint policy (HTTPS with a public DNS hostname; every IP literal, including shorthand, hex and IPv6 forms, is rejected; names that merely resolve to private addresses are not detected); explicit boolean annotations for every tool; skill frontmatter and length limits; that skills name only hosted tools and that every hosted tool is covered by a skill; and that `package.json`, the manifest and the changelog agree on the version. The tool list, scopes and annotations come from `scripts/tool_catalog.json`, a snapshot of the backend catalog. Refresh it with `npm run sync-catalog` (needs a sibling backend checkout or `CLOY_BACKEND_DIR`), then `npm run docs` to regenerate the tables below. A test compares the snapshot with the live backend whenever a checkout is present. None of this replaces host import or the official submission validation.

## Connect in ChatGPT

1. Deploy the backend transport at the public HTTPS `/api/v1/mcp` URL and meet the [OAuth requirements](#oauth-and-deployment-requirements) below. Keep discovery public and tools authenticated.
2. In ChatGPT on the web, open [Plugins](https://chatgpt.com/plugins), select the plus button, then **Add custom MCP server**. Workspace permissions and security restrictions (including Lockdown) apply to adding and using custom MCP servers. Enter a name and description, set **Server URL** to the exact MCP endpoint, choose **OAuth**, review the risk warning, select **I understand and want to continue**, then **Create as a plugin**. This replaces the earlier Developer mode flow, which the current documentation no longer describes.
3. Install the resulting plugin, start a new conversation, type `@` and select it. Complete CLOY account linking when prompted; never paste a CLOY password or token into chat.
4. Verify tool discovery, supported personas, an authorized scoped run, exact run status, paginated results and cancellation against a real test account. Write tools prompt for confirmation by default and ChatGPT treats tools without `readOnlyHint: true` as write actions. After changing tool metadata, open the connection in Plugins and select **Refresh**.
5. To bind the skills in this package to that registered connection, copy its technical ID (it starts with `plugin_asdk_app`) from the browser URL and give it to `@plugin-creator` in Work mode or `$plugin-creator` in Codex. This repository contains no invented ID. App references (`apps` / `.app.json`) are for local and workspace testing only; OpenAI does not accept them in submitted plugin ZIPs, and `mcp.json` is the connection that travels with the package.
6. Public distribution uses the **With MCP** submission flow in the [plugin submission portal](https://platform.openai.com/plugins). `SUBMISSION.md` in the source repository lists every field, the tool annotation justifications, reviewer account requirements and open blockers. Publishing to a workspace (Plugins, Personal, Publish) does not publish to the public directory.

Install from the published directory entry once it is approved. Until then build the archive with `scripts/package_plugin.py build` and import it in the OpenAI portal; restart the ChatGPT desktop app if it is open, and install `cloy-security` from it. Do not treat the development archive as a published directory entry.

## Use in Codex

Installed through a marketplace, the plugin works in Codex in the ChatGPT desktop app, and Codex CLI has a plugin browser (`/plugins`); the IDE extension does not support plugins. Codex clients on any surface can also connect to the server directly. The ChatGPT desktop app, CLI and IDE extension share `~/.codex/config.toml`:

```toml
[mcp_servers.cloy-security]
url = "https://mcp.clovinsec.com/api/v1/mcp"
default_tools_approval_mode = "writes"   # prompts for every tool not marked read-only
# disabled_tools = ["create_pipeline_run"]  # legacy duplicate of run_security_scan
```

Run `codex mcp login cloy-security` to start the OAuth flow (add `--no-browser` on a headless host). Policy for the plugin-bundled server uses `[plugins."cloy-security".mcp_servers.cloy-security]` with the same keys, `enabled_tools`, `disabled_tools` and per-tool `approval_mode`. Codex reads the server `instructions` returned at initialization. Credentials stay in Codex's OAuth store, never in this package.

## Use from the API and the Agents SDK

Both need an OAuth access token issued by the CLOY issuer for this resource. A REST API key or a legacy `cloy_mcp_` token is a different credential and is not accepted by the hosted OAuth path. Never commit a token.

Responses API remote MCP tool (`connector_id` is deprecated for models released after 1 September 2026; use `server_url`):

```json
{"type": "mcp", "server_label": "cloy_security", "server_url": "https://mcp.clovinsec.com/api/v1/mcp",
 "authorization": "<OAuth access token, sent on every request>",
 "allowed_tools": ["list_security_personas", "get_pipeline_status", "get_pipeline_results"],
 "require_approval": "always"}
```

Agents SDK (Python): `HostedMCPTool(tool_config={...same object...})` lets OpenAI call the server, or `MCPServerStreamableHttp(params={"url": ..., "headers": {"Authorization": f"Bearer {token}"}}, cache_tools_list=True)` connects from your process. MCP Python SDK v2 clients probe `server/discover` first and fall back to the legacy handshake, which this server supports. Keep `allowed_tools` or `tool_filter` narrow and keep approvals on for state-changing tools.

## OAuth and deployment requirements

| Requirement | Detail |
|---|---|
| Protected resource metadata | Public `GET /.well-known/oauth-protected-resource/api/v1/mcp` (RFC 9728) whose `resource` is the exact MCP URL ChatGPT sends as the `resource` parameter, with `authorization_servers` naming the issuer. Unauthenticated calls return `401` with `WWW-Authenticate: Bearer resource_metadata="..."` |
| Issuer metadata | RFC 8414 or OpenID discovery with `issuer`, `authorization_endpoint`, `token_endpoint` and `code_challenge_methods_supported` containing `S256` (a server that omits it is unsupported) |
| Redirect URI | With `authorization_response_iss_parameter_supported: true` and an `iss` on every authorization response (success and error, exactly equal to `issuer`), allow `https://chatgpt.com/connector_platform_oauth_redirect`; otherwise allow the callback-specific `https://chatgpt.com/connector/oauth/{callback_id}` shown during setup |
| Client registration | Client ID Metadata Documents (`client_id_metadata_document_supported: true`; ChatGPT's client is `https://chatgpt.com/oauth/client.json` and signs token requests with `private_key_jwt` or uses `none`), dynamic registration (`registration_endpoint`), or a predefined client. The MCP 2026-07-28 revision deprecates DCR in favor of CIMD |
| Tokens | Echo the `resource` parameter into the access token audience; the server verifies issuer, audience, expiry, scopes and workspace membership on every request |
| Scopes | Request only what a workflow needs. Write scopes should arrive through a scope challenge (`insufficient_scope`) rather than the first consent screen |
| Enterprise workspace domains | Advertise and enable `openid` and `email`, and expose a UserInfo endpoint returning `email` and `email_verified: true` |
| Domain verification | Serve the portal's exact token as plain text at `https://<mcp-host or parent>/.well-known/openai-apps-challenge` |
| Optional | OpenAI-managed mTLS (certificate SAN `mtls.prod.connectors.openai.com`, issued under the published OpenAI connectors CA) and the published ChatGPT connector IP ranges. Neither replaces OAuth |

A Secure MCP Tunnel or a temporary tunnel is useful for private testing but does not satisfy public submission, which needs a stable public HTTPS endpoint.

## Workflows, tools and scopes

| Skill | Use |
|---|---|
| `security-run` | Discover personas and approved assets, start one idempotent run, stop on unresolved billing reconciliation |
| `security-results` | Run status, paginated finding summaries and report summaries |
| `security-cancel` | Request cancellation and verify the persisted state |
| `security-account` | Capabilities, subscription status, entry-cost quote, first-run check |
| `security-monitoring` | Run history, bounded monitoring, metrics, CI/CD template metadata |
| `security-posture` | Read-only evidence: vulnerabilities, exposures, runtime protection, MCP and AI governance, identity, cyber insurance, OT, endpoints |
| `security-changes` | Confirmation-gated changes to CLOY records, requests, revocations and report share links |
| `services-delivery` | Read-only Cyber Services engagement delivery state (SLA, authorization, agreement, billing, delivery, guest access) as counts and states |

`create_pipeline_run` remains a legacy backend tool, not an alternate retry path for this package. Follow the live schemas: the backend determines target and engagement inputs, persona identifiers, pagination and permissions. Identity and tenant come from validated OAuth credentials, never from model arguments.

<!-- BEGIN GENERATED:scopes -->
| Scope | Access | Purpose | Tools needing it |
|---|---|---|---|
| `agents:execute` | read, includes state-changing tools | Start a security scan on an approved asset | 5 |
| `agents:read` | read | Personas, agent results, capabilities, OT security posture, enforcement status | 17 (1 of them also need other scopes, see below) |
| `assets:read` | read | Approved and discovered assets | 3 |
| `billing:read` | read | Subscription status and entry-cost quotes | 3 (1 of them also need other scopes, see below) |
| `compliance:read` | read | Compliance posture | 8 |
| `endpoint:read` | read | Sensor-enrolled endpoint fleet posture | 8 |
| `exposures:read` | read | Attack-surface and CTEM exposures | 9 |
| `exposures:write` | state-changing | File a CTEM remediation approval request | 1 |
| `findings:read` | read | Findings and prioritized vulnerabilities | 4 |
| `findings:write` | state-changing | Change vulnerability state, link existing tickets | 2 |
| `gateway:read` | read | AI gateway, MCP governance and AI governance posture | 34 |
| `identity:read` | read | Agent identity, credential leases and delegation | 6 |
| `identity:write` | state-changing | Revoke credential leases and agent delegations | 2 |
| `insurance:read` | read | Cyber-insurance readiness evidence | 11 |
| `pipeline:read` | read | Run status, results, history, metrics and CI/CD metadata | 8 (1 of them also need other scopes, see below) |
| `pipeline:write` | state-changing | Cancel a run (and the legacy run start) | 2 |
| `rasp:read` | read | Runtime protection and MCP server registry | 7 |
| `rasp:write` | state-changing | Resolve or reopen runtime alerts, draft policies, request MCP quarantine | 3 |
| `reports:read` | read, includes state-changing tools | Report summaries, report content and expiring share links | 3 |
| `vulnerabilities:read` | read | Vulnerability assessment data | 1 |
| `agents:read` + `billing:read` + `pipeline:read` | read | Needs all of: Personas, agent results, capabilities, OT security posture, enforcement status, Subscription status and entry-cost quotes, Run status, results, history, metrics and CI/CD metadata | 1 |
<!-- END GENERATED:scopes -->

A tool call needs every scope listed for it and the matching local workspace permission, so installing the package grants nothing.

Useful private test prompts: "Show my available security personas"; "Run the selected persona against my approved test asset"; "Show findings for run [returned ID]"; "Cancel run [returned ID]". Replace the ID with a real returned value. Failed or queued execution must never be reported as a successful assessment. Cancellation requested and cancellation completed are distinct states. No background notification or custom UI is provided by this release.

## Runs awaiting billing reconciliation

If a start's credit debit or queue hand-off outcome is unknown, the backend flags the run and the skills stop new assessments for the workspace. Only a CLOY billing operator can settle it, from the admin console against the run-tagged ledger record (refund, keep charge, no charge or manual). Monitoring then shows dispatchState `reconciled` and assessments can resume. No plugin tool can refund credits or clear the flag; give support the run ID instead.

## Approved execution scope

Before starting a run, an administrator authorizes an existing active discovered asset using the authenticated `POST /api/v1/mcp/assets/{assetId}/authorization` management endpoint. This endpoint requires `integrations:manage` and `agents:execute` permissions. Supply bounded `userIds`, canonical `personas`, exact public URL `targets`, `expiresInSeconds` (60-86400), `maxTimeout` (60-14400), and `maxIterations` (1-50). The backend stamps the current approver and approval time, signs the tenant-and-asset-bound grant, and verifies current workspace permissions. Editing asset metadata does not create a valid grant. `DELETE` on the same endpoint revokes it. JWT signing-key rotation invalidates existing grants; an administrator must authorize them again.

Both start tools require the approved `assetId` and a stable `idempotencyKey` of 1-128 characters alongside `target`. Reuse the key only when retrying an identical run request. Run limits cannot exceed the approved grant; an expired, unsigned, revoked, cross-tenant, or out-of-scope grant is denied before billing. Use `get_assets` with `assets:read` to discover existing asset IDs; authorization is an administrative API operation and is not exposed as a model tool. Results contain paginated finding summaries, capped at 20 findings per page, excluding raw evidence and internal run metadata. `get_reports` lists authorized report summaries; `get_report` and `get_report_link` read one report and mint an expiring share link.

Billing diagnostics do not require a positive prepaid balance. Quotes use canonical entry pricing, do not reserve credits, and disclose possible later usage. The plugin never links to a purchase, upgrade or checkout page. Monitoring is a bounded tenant snapshot with explicit sample truncation, queue availability, recent pipeline-consumer observations and reconciliation flags. A heartbeat does not prove execution readiness. New billing consent requires `billing:read` plus current local `billing:view` permission. Ordinary REST API keys are not interchangeable with the hosted OAuth or legacy MCP token credentials.

## Release checks

Run package validation and tests and the backend MCP, auth and pipeline tests. Verify OAuth linking, expired and wrong-audience tokens, tenant isolation, scope denial and step-up consent, authorized target enforcement, run acceptance, restart recovery, execution failure, pagination and cancellation in a running stack. Confirm there are no credentials or sensitive evidence in logs or exported assets. Bump `version` for every change users install (installed copies stay on the old version until it changes). Publishing remains a separate account action.

Official references (read 6 November 2026): [package your plugin](https://developers.openai.com/plugins/build/plugins), [build an MCP server](https://developers.openai.com/plugins/build/mcp-server), [authentication](https://developers.openai.com/plugins/build/auth), [submit plugins](https://developers.openai.com/plugins/deploy/submission), [remote MCP review requirements](https://developers.openai.com/plugins/deploy/app-review), [plugin guidelines](https://developers.openai.com/plugins/plugin-guidelines), [MCP specification 2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28).
