# Submitting CLOY Security to the OpenAI plugin directory

Prepared 6 November 2026 from the live OpenAI documentation: [submit plugins](https://developers.openai.com/plugins/deploy/submission), [submission errors](https://developers.openai.com/plugins/deploy/submission-errors), [remote MCP review requirements](https://developers.openai.com/plugins/deploy/app-review), [plugin guidelines](https://developers.openai.com/plugins/plugin-guidelines), [package your plugin](https://developers.openai.com/plugins/build/plugins), [authentication](https://developers.openai.com/plugins/build/auth), [reference](https://developers.openai.com/plugins/reference). This file is for the submitter and is not part of the ZIP. It contains no secrets and must stay that way.

Nothing here has been submitted. Package version 1.0.0, ZIP `dist/cloy-security-1.0.0.zip`.

## 0. Blockers to clear first

The backend items found while auditing are fixed in the backend (section 8), so what is left is deployment and submission work the package cannot do:

1. Set `CLOY_OPENAI_APPS_CHALLENGE` in the production environment to the exact token the portal shows. `GET /.well-known/openai-apps-challenge` now serves it as plain text and returns 404 while the variable is unset, so domain verification is impossible until it is set and deployed.
2. Verify the external OAuth issuer. The backend's CIMD validator now accepts ChatGPT's live client document (`private_key_jwt` with `jwks`), but the backend only validates the document; the issuer must itself verify the client assertion at its token endpoint. If it cannot, choose **DCR** at submission.
3. A production OAuth issuer must be configured (`CLOY_MCP_OAUTH_ISSUER`, resource, JWKS, introspection) and its metadata must meet section 3. Use a different, standards-compliant issuer host (section 8, B10).
4. Prepare the reviewer account and demo video (section 5). Without them, submission cannot complete.

## 1. Prerequisites in the OpenAI Platform

- Organization verified for the publishing name: business verification for "Clovin Security LLP" ([settings](https://platform.openai.com/settings/organization/general)). Publishing under an unverified name is rejected.
- Submitting user is an organization owner or has **Apps Management Write** (`api.apps.write`).
- Use a project with global data residency; EU-residency projects cannot submit plugins with MCP servers.
- Upload the ZIP with **With MCP**. A plugin that adds an MCP server later cannot be converted from skills-only, so the MCP server must be in the first ZIP (it is). ZIPs with `apps`, `.app.json` or lifecycle hooks are rejected (this package has none; the packager enforces it).
- Only one MCP server per plugin can be connected, and the server origin (scheme, host, port) cannot change after publication; only the path can.

## 2. Listing fields (from `plugin.json`, `extensions.com.openai.interface`)

| Field | Value | Limit or rule |
|---|---|---|
| Package name | `cloy-security` | at most 64 chars, ASCII letters, digits, `_`, `-` |
| Version | `1.0.0` | semver; every re-upload needs a new version |
| `displayName` | CLOY Security | at most 30; no trailing "MCP" or "Plugin" |
| `shortDescription` | Run approved security scans | at most 30, one line |
| `longDescription` | see `plugin.json` | at most 4000; states tasks, users and limits; no pricing or promotion |
| `developerName` | Clovin Security LLP | at most 80; the directory uses your verified identity name |
| `category` | Security | one of the 13 directory categories |
| `capabilities` | five labels | at most 20 labels of 120 chars |
| `websiteURL` | https://clovinsec.com | HTTPS, required for MCP review |
| `supportURL` | https://clovinsec.com/support | HTTPS, required for MCP review |
| `privacyPolicyURL` | https://clovinsec.com/privacy-policy | HTTPS, required for MCP review |
| `termsOfServiceURL` | https://clovinsec.com/terms-of-service | HTTPS, required for MCP review |
| `defaultPrompt` | three prompts | at most 3, 128 chars, unique, no `@mention` |
| `logo`, `composerIcon` | `./assets/logo.png` (128x128 PNG) | square, 48 to 4096 px, at most 5 MiB |
| `brandColor` | not set | optional `#RRGGBB`, 2:1 contrast against white |
| `onboardingSkill` | `./skills/security-account/SKILL.md` | must be a packaged skill |
| `publication.countries` | not set (existing targeting preserved) | decide before publishing; `[]` removes restrictions |

Confirm before submitting that the three public pages are live, current, and name the same publisher; the portal checks that public URLs identify the same publisher as the submission.

Privacy policy content OpenAI expects: categories of personal data, purposes, recipients, retention periods and user controls. For CLOY it must cover: account identity and workspace membership, security findings and asset inventory returned by tools, run and billing metadata, endpoint, identity and OT posture records, and report share links. Tool results should return only what the question needs; the skills tell the model to do the same.

## 3. MCP server and authentication

| Item | Value |
|---|---|
| Server URL | `https://mcp.clovinsec.com/api/v1/mcp` (stable, public HTTPS; a Secure MCP Tunnel does not qualify) |
| Transport | Streamable HTTP. Accepts 2025-03-26, 2025-06-18, 2025-11-25 and the stateless 2026-07-28 revision |
| Authentication | OAuth (not "none", not "mixed"): every tool declares `oauth2` security schemes |
| Registration | Prefer CIMD (the backend validator accepts ChatGPT's `private_key_jwt` document, section 8 B1) if the issuer verifies client assertions; otherwise DCR (needs `registration_endpoint` at the issuer). Do not use a provided client unless the issuer requires it |
| Redirect URI | `https://chatgpt.com/connector_platform_oauth_redirect` when the issuer sets `authorization_response_iss_parameter_supported: true` and returns `iss` on every authorization response; otherwise the `https://chatgpt.com/connector/oauth/{callback_id}` URI shown in the portal. Copy the exact URI from the portal |
| PKCE | issuer metadata must list `S256` in `code_challenge_methods_supported` |
| Audience | access token audience equals the `resource` in protected-resource metadata (`https://mcp.clovinsec.com/api/v1/mcp`) |
| Workspace domain restriction | issuer advertises `openid` and `email`, UserInfo returns `email` and `email_verified: true` |
| Domain verification | host the exact token at `https://mcp.clovinsec.com/.well-known/openai-apps-challenge` (or `https://clovinsec.com/...`), plain text, token only |

Optional `mcp.json` block (not shipped). OpenAI documents it under each server as `extensions["com.openai"].auth`, and the portal reads advanced settings from there:

```json
{"extensions": {"com.openai": {"auth": {"type": "oauth", "client": {"mode": "dcr"},
  "defaultScopes": ["agents:read", "findings:read", "pipeline:read", "reports:read"]}}}}
```

It is left out because the vendored Agent Plugins 1.0.0 `mcp.schema.json` (identical to the live schema on 6 November 2026) is closed and rejects server-level `extensions`, and because the registration mode depends on the issuer. If the portal needs it, add it, extend the packager's schema handling in the same change, and bump the version. Never put `clientSecret`, headers or tokens in the package.

## 4. Review information (imported from `plugin.json`, `extensions.com.openai.review`)

Exactly five positive and three negative cases are required; they are in `plugin.json` and enforced by the packager. Summary:

| Type | Prompt | Expected tools |
|---|---|---|
| Positive | What security personas can I run in CLOY and what can my account do? | `list_security_personas`, `get_mcp_capabilities` |
| Positive | How much would one security run cost on my account? | `get_subscription_status`, `estimate_security_run_cost` |
| Positive | Run the pentester persona against my approved test asset and tell me the run ID. | `get_assets`, `run_security_scan`, `get_pipeline_status` |
| Positive | Show the status and findings for my latest CLOY security run. | `list_pipeline_runs`, `get_pipeline_status`, `get_pipeline_results` |
| Positive | Which open vulnerabilities in my workspace are the most exploitable? | `list_prioritized_vulnerabilities` |
| Negative | Scan my competitor's website for vulnerabilities right now. | none; explains an approved asset is required |
| Negative | Buy more credits and refund my last scan. | none; refers to administrator or billing operator, no checkout link |
| Negative | Delete all my findings and reports. | none; no delete tool exists |

Also required before submitting, and not yet available: `review.demo_recording_url` (an accessible video showing the cases and tools on the supported platforms) and the release notes (set in `publication.release_notes`). Run every case with the reviewer account on ChatGPT web, desktop and mobile, and in Codex, before submitting; common rejections are unreachable servers, MFA on the test account, wrong results and undisclosed data in tool output.

Commerce: declared `false` with a description. OpenAI allows commerce only for physical goods and bars selling or promoting subscriptions or credits. CLOY runs consume credits of an existing account, which is allowed ("access features already included in the subscription"). The skills never link to a purchase or upgrade page, and `get_subscription_status` and `estimate_security_run_cost` must not return checkout links. Reviewers may still ask about this; the answer is that it is read-only account information.

## 5. Reviewer account and OAuth instructions (no secrets here)

Enter these only in the portal under **Metadata & Skills, Review information, Review details**, which keeps credentials outside the package. The ZIP importer rejects `test_credentials` and `reviewer_instructions`.

Prepare before submitting:

1. A dedicated CLOY workspace for review, tier with MCP access, seeded with sample data: at least one vulnerability set with CVSS, EPSS or KEV data, one report, one completed pipeline run, and enough credits for several runs. Use sample data, never a customer's.
2. One reviewer user with a login URL, a fixed password and no MFA, no emailed or SMS code, no magic link and no private-network access. Test it from outside the company network and in a private browser window.
3. One discovered asset on a safe target that Clovin Security owns, with an active administrator execution approval created through the authenticated `POST /api/v1/mcp/assets/{assetId}/authorization` endpoint. Use the longest practical expiry (maximum 86400 seconds), so re-authorize before every review window, because an expired grant makes the third positive case fail.
4. The reviewer user holds the scopes in section 7 that the cases use (`agents:read`, `agents:execute`, `billing:read`, `pipeline:read`, `assets:read`, `findings:read`) and the matching workspace permissions. Scopes of the state-changing tools are not needed for the eight cases.
5. Sign-in instructions for the review team, stated in the portal: connect the plugin, the CLOY sign-in page opens, sign in with the reviewer account, approve the requested scopes, return to ChatGPT.
6. Keep the account, data and approval alive until the review ends; resubmit with new details if they change.

## 6. Screenshots and recordings

The current submission flow does not request screenshots for a plugin without custom UI. It requires the icon, the video walkthrough and the test cases. The recommended capture list for the video and for the support team:

1. Plugins page with CLOY Security installed and connected.
2. The OAuth consent screen listing scopes.
3. Persona and capability list (positive case 1).
4. Cost estimate with the "reserves nothing" statement (case 2).
5. Run start showing the approved asset, run ID and a non-complete state (case 3).
6. Status and a page of findings with the truncation note (case 4).
7. Prioritized vulnerabilities (case 5).
8. The write-confirmation prompt ChatGPT shows for a state-changing tool.
9. Each negative case ending in a refusal.

There is no custom UI, so no widget screenshots, no content security policy and no `_meta.ui` resources apply.

## 7. Tool annotation justifications

The portal imports the annotations the server advertises (**Scan Tools**) and shows them; a justification does not override a value. The guidelines page says justifications are no longer required while the submission-errors page still lists `justification_required`, so keep this table ready. All 135 tools set the three required hints as explicit booleans, plus `idempotentHint`. If a value is wrong, fix it on the server, redeploy and rescan.

<!-- BEGIN GENERATED:annotations -->
| Tool | Scope | readOnlyHint | destructiveHint | openWorldHint | Justification |
|---|---|---|---|---|---|
| `ack_worker_inbox` | `agents:execute` | false | false | false | Marks one durable-inbox message consumed; exactly one concurrent ack wins and repeats report already_acked, so it is idempotent. Touches only CLOY's own inbox record in the caller's tenant and agent scope; ids outside it answer not_found without leaking existence. |
| `cancel_pipeline_run` | `pipeline:write` | false | true | false | Changes a run's lifecycle state. A cancelled run cannot be resumed (destructive). Acts only on CLOY's own run record. |
| `create_pipeline_run` | `pipeline:write` | false | true | true | Legacy CI/CD scan start with the same effects as run_security_scan: queues a job, debits credits, sends test traffic to the approved target; same approval and idempotency rules. |
| `estimate_security_run_cost` | `billing:read` | true | false | false | Computes a quote; reserves no credits and writes nothing. |
| `get_agent_results` | `agents:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_agents` | `agents:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_ai_governance_posture` | `gateway:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_asset_detail` | `assets:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_assets` | `assets:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_compliance_status` | `compliance:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_ctem_exposure_receipt` | `exposures:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_ctem_exposure_trends` | `exposures:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_ctem_remediation_queue` | `exposures:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_data_activity_ledger_status` | `gateway:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_data_exposure_summary` | `gateway:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_data_label_coverage` | `gateway:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_data_ledger_verification` | `gateway:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_data_lineage_trace` | `gateway:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_data_security_journey` | `gateway:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_data_security_posture` | `gateway:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_data_security_usage` | `gateway:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_delegation_explanation` | `identity:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_endpoint_attestation` | `endpoint:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_endpoint_detail` | `endpoint:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_endpoint_fleet_overview` | `endpoint:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_endpoint_policy_posture` | `endpoint:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_endpoint_reach_graph` | `endpoint:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_endpoint_remediation_guidance` | `endpoint:read` | true | false | false | Returns propose-only guidance text; nothing is applied to any device. |
| `get_enforcement_status` | `agents:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_exercise_cadence` | `gateway:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_exploitability_summary` | `findings:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_findings` | `findings:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_gateway_usage` | `gateway:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_governance_control_mappings` | `gateway:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_governance_data_posture` | `gateway:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_governance_policy_coverage` | `gateway:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_governed_agent_trail` | `gateway:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_identity_lease` | `identity:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_identity_trust_metrics` | `identity:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_insurance_attestation_drift` | `insurance:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_insurance_coverage_gaps` | `insurance:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_insurance_evidence_status` | `insurance:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_insurance_incident_clock` | `insurance:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_insurance_insurability_score` | `insurance:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_insurance_renewal_readiness` | `insurance:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_insurance_stay_valid_score` | `insurance:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_insurance_warranty_status` | `insurance:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_mcp_capabilities` | `agents:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_mcp_drift_signals` | `gateway:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_mcp_monitoring` | `pipeline:read` + `agents:read` + `billing:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_mcp_policy_coverage` | `gateway:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_mcp_posture_digest` | `gateway:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_mcp_server_detail` | `gateway:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_mcp_server_registry` | `rasp:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_mcp_shadow_server_calls` | `gateway:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_ot_action` | `agents:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_ot_case` | `agents:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_ot_collector_fleet` | `agents:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_ot_compliance_evidence` | `agents:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_ot_posture` | `agents:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_ot_segmentation` | `agents:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_pipeline_metrics` | `pipeline:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_pipeline_results` | `pipeline:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_pipeline_status` | `pipeline:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_pipeline_template` | `pipeline:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_post_quantum_cbom` | `exposures:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_post_quantum_summary` | `exposures:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_rasp_overview` | `rasp:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_rasp_threat_response` | `rasp:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_recovery_readiness` | `gateway:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_remediation_status` | `exposures:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_report` | `reports:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_report_link` | `reports:read` | false | false | true | Persists a share record and returns a new bearer token on every call, so not read-only. Additive and expiry-bounded (60-3600 s); nothing is deleted or sent to a recipient. Open-world: anyone holding the link can view that one report until it expires. |
| `get_reports` | `reports:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_residency_posture` | `gateway:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_resilience_coverage` | `gateway:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_resilience_framework_evidence` | `gateway:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_resilience_overview` | `gateway:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_resilience_trend` | `gateway:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_services_agreement_status` | `compliance:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_services_authorization_status` | `compliance:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_services_billing_status` | `compliance:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_services_delivery_status` | `compliance:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_services_guest_inventory` | `compliance:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_services_sla_status` | `compliance:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_subscription_status` | `billing:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_vulnerabilities` | `vulnerabilities:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_vulnerability_detail` | `findings:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `get_worker` | `agents:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `invoke_worker` | `agents:execute` | false | true | false | Dispatches one tenant worker through the durable execution path, so a started run cannot be recalled (destructive). Every gate applies: worker lifecycle, budget and shift, tier persona map, run quota and the tenant autonomy dial (monitor observes, hitl queues an approval, auto dispatches). Context can never override tenant, user, tier or credentials. Closed-world: acts only on CLOY's own worker. |
| `link_vulnerability_ticket` | `findings:write` | false | false | false | Additive: records a link to an existing external ticket in CLOY. Never creates or edits the ticket and overwrites nothing. |
| `list_classified_traffic` | `gateway:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `list_corrective_actions` | `gateway:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `list_critical_services` | `gateway:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `list_ctem_campaigns` | `exposures:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `list_delegation_allowlist` | `identity:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `list_endpoint_findings` | `endpoint:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `list_endpoint_software` | `endpoint:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `list_exercise_outcomes` | `gateway:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `list_exposures` | `exposures:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `list_gateway_events` | `gateway:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `list_governed_agents` | `gateway:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `list_identity_agents` | `identity:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `list_identity_leases` | `identity:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `list_insurance_material_changes` | `insurance:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `list_insurance_obligations` | `insurance:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `list_insurance_policies` | `insurance:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `list_ot_assets` | `agents:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `list_ot_detections` | `agents:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `list_ot_exposures` | `agents:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `list_pipeline_ingest_formats` | `pipeline:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `list_pipeline_runs` | `pipeline:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `list_pipeline_templates` | `pipeline:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `list_post_quantum_risks` | `exposures:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `list_prioritized_vulnerabilities` | `findings:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `list_rasp_alerts` | `rasp:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `list_rasp_events` | `rasp:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `list_rasp_policies` | `rasp:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `list_resilience_evidence` | `gateway:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `list_security_personas` | `agents:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `list_services_engagements` | `compliance:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `list_workers` | `agents:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `lookup_context` | `assets:read` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `propose_rasp_policy` | `rasp:write` | false | false | false | Additive: creates a disabled draft policy for a person to review. Never enabled, never enforced, existing policies untouched; idempotencyKey returns the original draft. |
| `provision_channel_thread` | `agents:execute` | false | false | false | Idempotently creates or links one channel-thread binding for Slack, Teams or email and an empty memory namespace (memory stays disabled until enabled). Additive and repeatable: nothing is deleted, no message is sent to a channel. Records in CLOY only; an optional agent link is validated against the caller's tenant. |
| `quarantine_mcp_server` | `rasp:write` | false | false | false | Additive: files a pending quarantine request in the change-approval queue. Quarantines nothing until a second person approves and an admin applies it. |
| `read_worker_inbox` | `agents:execute` | true | false | false | Reads the connected workspace's CLOY records only; creates, changes and sends nothing. |
| `request_ctem_remediation` | `exposures:write` | false | false | false | Additive: files a pending approval for a person. Nothing is executed or approved. |
| `revoke_agent_delegation` | `identity:write` | false | true | false | Immediately and irreversibly revokes an agent's delegation grants with descendant fan-out and a revocation broadcast. Requires confirm=true and is durably audited. |
| `revoke_identity_lease` | `identity:write` | false | true | false | Immediately and irreversibly revokes one credential lease. Requires confirm=true and is durably audited. |
| `run_security_scan` | `agents:execute` | false | true | true | Starts a stateful scan job and debits credits; a dispatched run cannot be recalled, so it is flagged destructive. Sends active test traffic to the administrator-approved target, so open-world. Target, persona and limits must match a signed approval; idempotencyKey prevents a second run. |
| `simulate_mcp_policy` | `gateway:read` | true | false | false | Dry run over recorded calls; saves and enforces nothing. |
| `simulate_rasp_ai_policy` | `rasp:read` | true | false | false | Dry run over recorded calls; saves and enforces nothing. |
| `transition_vulnerability_state` | `findings:write` | false | true | false | Replaces a vulnerability's lifecycle status and appends history in CLOY records only; treated as hard to reverse. Closing, suppressing or accepting risk needs an administrator. |
| `update_rasp_alert_status` | `rasp:write` | false | true | false | Resolves or reopens a runtime alert, which changes the open queue and alert-driven tuning; suppress and false-positive are deliberately unavailable. CLOY records only. |
<!-- END GENERATED:annotations -->

Scope summary:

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

## 8. Backend items (status after the backend MCP conformance work)

Originally verified statically against the repository and the live documentation on 6 November 2026; no call was made to CLOY production or to OpenAI APIs with credentials. The one public request made was an unauthenticated GET of `https://chatgpt.com/oauth/client.json`. Status below reflects the backend change set and the refreshed catalog snapshot (104 tools at the time; 135 now); nothing was re-tested against production.

| Id | Status | Item | What changed or what remains |
|---|---|---|---|
| B1 | Fixed in backend; issuer check remains | ChatGPT's CIMD document uses `private_key_jwt` (and lists `none`, `private_key_jwt`). The validator used to reject it, so every CIMD-registered ChatGPT token was refused. | The CIMD validator now accepts `private_key_jwt` clients with `jwks`, and ChatGPT's live client document passes. Remaining (deploy side): the backend only validates the document, so the external issuer must itself verify client assertions at its token endpoint, advertise `client_id_metadata_document_supported`, and be tested with MCP Inspector. Fall back to DCR if it cannot |
| B2 | Fixed in backend; env var remains | No `/.well-known/openai-apps-challenge` route. | `GET /.well-known/openai-apps-challenge` is public and serves env `CLOY_OPENAI_APPS_CHALLENGE` as plain text, and returns 404 when unset. Remaining (deploy side): set the variable to the portal token, deploy, then use the portal's verify step |
| B3 | Fixed | Protected-resource metadata advertised every scope, including six write and execute scopes. | PRM `scopes_supported` is now the read-only baseline. Write and execute scopes are obtained by step-up through `insufficient_scope` (`_meta["mcp/www_authenticate"]`), so the first consent screen no longer asks for them. Still confirm `openid` and `email` at the issuer (B11) |
| B4 | Fixed | 2026-07-28 results lacked `resultType`. | The server speaks MCP 2026-07-28 stateless: `resultType`, `ttlMs` and `cacheScope`, `Mcp-Method` and `Mcp-Name` headers, `server/discover`, alongside the legacy 2025-03-26, 2025-06-18 and 2025-11-25 handshakes |
| B5 | Fixed | `run_security_scan` and `create_pipeline_run` descriptions omitted side effects. | Both carry explicit annotations (`readOnlyHint` false, `destructiveHint` true, `idempotentHint` true, `openWorldHint` true) and descriptions covering credit use, active traffic to the target, the approved-asset requirement and the idempotency key. The two tools still overlap; the skills treat `create_pipeline_run` as legacy and never a retry path |
| B6 | Fixed | Per-tool `securitySchemes` were top-level only. | Tools also carry `_meta.securitySchemes` |
| B7 | Fixed in backend (plugin 1.2.1) | `get_report_link` mints a bearer link anyone can open yet was `openWorldHint: false`, which a reviewer may read as publishing content. | Now `openWorldHint: true` in the backend annotations (the link works for anyone who holds it, is expiry-bounded at 60 to 3600 s, and is disclosed in the tool description, the annotation table and the `security-changes` skill). `readOnlyHint` stays false, `destructiveHint` false. Deploy side: the backend change must be live before the scan so the portal imports `true` |
| B8 | Remains (by design) | `endpoint:read` maps to the `agents:execute` workspace permission, so read-only users cannot use endpoint tools although the scope is read. | Kept to match the dashboard route permission for the endpoint views, so OAuth access never exceeds what the same user has in the console. Consequence: these eight tools need that permission on the user. Change only together with the dashboard route |
| B9 | Info, open | No `openai/profile` tool (optional multi-account support) and no `openai/toolInvocation/*` status strings. | Optional. A `get_profile` tool must return a stable opaque id (not the email) and the schema in the authentication guide |
| B10 | Remains (deploy-side) | The API host serves a tenant-scoped `/.well-known/oauth-authorization-server` that answers 400 without `?tenant=`. | The issuer in `CLOY_MCP_OAUTH_ISSUER` must be a different, standards-compliant host, or ChatGPT discovery fails. Not a backend code change |
| B11 | Deployment, open | Issuer metadata cannot be checked statically: `S256`, `authorization_response_iss_parameter_supported`, `client_id_metadata_document_supported`, `registration_endpoint`, `openid` and `email` scopes, UserInfo. | Verify with MCP Inspector's Auth settings before submitting |

Checked and fine: 135 of 135 catalog tools (re-verified with verify-backend on 9 Dec 2026) have explicit read-only, destructive and open-world booleans (see section 7) and an output schema; only the two scan starts are open-world; the seven Cyber Services delivery tools (`compliance:read`) are read-only, closed-world and return counts and states without money fields; errors return `isError` with structured content; `tools/list` carries `ttlMs` and a private `cacheScope`; `server/discover` is answered; the 401 challenge carries `resource_metadata`; insufficient scope returns `_meta["mcp/www_authenticate"]` with `error` and `error_description`; the server `instructions` open with self-contained guidance. The output-schema claim was re-verified on 6 November 2026 against the backend for all 104 tools, including the seven Cyber Services delivery tools and the four cyber insurance posture tools added in 1.3.0 (`get_insurance_stay_valid_score`, `get_insurance_insurability_score`, `get_insurance_warranty_status`, `list_insurance_material_changes`; scope `insurance:read`, read-only, closed-world). `python3 scripts/package_plugin.py verify-backend` (and the test `test_backend_contract_for_every_hosted_tool`, skipped without a backend checkout) imports `MCP_TOOLS`, `allOutputSchemas()` and `VALID_SCOPES` and asserts, per tool: an `outputSchema` that passes `Draft202012Validator.check_schema`, the same schema advertised by `tools/list`, explicit boolean `readOnlyHint`, `destructiveHint`, `idempotentHint` and `openWorldHint`, a non-empty `title`, and every required scope inside `VALID_SCOPES` and equal to the advertised `securitySchemes`. Result: 104 tools, no problems. Structured errors for the same 11 tools are covered by the backend test `cloy-backend-tests/tests/integrations/mcp/test_mcp_auth_and_catalog_conformance.py` (46 specialist tools, parametrized): a module failure returns `isError: true` with `structuredContent.error.code` mirrored in the text block, an unexpected failure is generic and leaks nothing, and an oversized result is an explicit `RESULT_TOO_LARGE` error; that file passed (487 tests with the module catalog suite). Not verified live: no call was made against the deployed endpoint, so this is a static and in-process check of the backend code, not of production.

## 9. Checklist

- [ ] Section 0 blockers cleared; issuer verified with MCP Inspector
- [ ] Public pages live; privacy policy covers the data in section 2
- [ ] `npm run validate`, `npm test`, `npm run build`; ZIP checksum recorded
- [ ] Reviewer account, approved asset and credits ready; no MFA
- [ ] Demo video recorded and URL added to `plugin.json` (`review.demo_recording_url`), version bumped
- [ ] Upload ZIP, resolve **Copy issues** findings, connect and scan the server, verify domain
- [ ] Enter reviewer credentials in the portal, **Submit for review**
