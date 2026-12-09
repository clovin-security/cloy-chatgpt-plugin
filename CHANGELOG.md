# Changelog

## 1.0.0 - 9 December 2026

Versioning reset: versioning restarts at 1.0.0 for the first public release; earlier internal numbers (1.3.x) were never published. MIT `LICENSE` added and declared in the manifest. No tool, skill or command change.

Earlier internal history, kept for reference:

## 1.3.2 - 9 December 2026

- Default MCP endpoint is now `https://mcp.clovinsec.com/api/v1/mcp` (`mcp.json`, docs, tests). The server's OAuth metadata names the `mcp.` host as resource and issuer; `api.clovinsec.com` reaches the same backend and stays valid as a `--endpoint` override.
- Added skills `security-resilience` (the 10 Cyber Resilience read tools) and `security-context` (`lookup_context`). The catalog snapshot (`scripts/tool_catalog.json`) and generated README / SUBMISSION tables now cover 131 tools; the package carries 12 skills.

Versioning follows semver and this repository's convention: any change to a manifest, skill or connection config that users install is a release, because installed copies stay on the old version until it changes.

## 1.3.1 - 6 November 2026

Patch release: documentation and metadata correction, no tool, skill, scope or endpoint change.

- README scope table: a scope row now counts every tool that needs it. `pipeline:read` is needed by 8 tools (7 alone plus `get_mcp_monitoring`, which also needs `agents:read` and `billing:read`), `agents:read` by 15, `billing:read` by 3. The old table counted only tools whose scope list was exactly that scope (7, 14, 2), which hid `get_mcp_monitoring`. The generator in `scripts/package_plugin.py` was changed, not the numbers by hand.
- Re-verified the output-schema, annotation, title and scope contract of all 104 tools against the backend (new `verify-backend` action and test), including the seven Cyber Services delivery tools and the four cyber insurance posture tools; no problems found. SUBMISSION.md notes updated and its stale listing version corrected.

## 1.3.0 - 6 November 2026

Minor release: four new read-only hosted tools, additive skill guidance, no removed tools, no endpoint change.

- Add cyber insurance posture guidance to `security-posture` for `get_insurance_stay_valid_score`, `get_insurance_insurability_score`, `get_insurance_warranty_status` and `list_insurance_material_changes` (scope `insurance:read`, live permission `insurance:view`). The scores are CLOY measures from stored evidence, not insurer ratings: a null percent or score means nothing could be scored (never 0 or 100), and not_assessed, stale and attested_only are never reported as met. Warranty status omits clause wording; material changes are detections only and never scan, acknowledge or notify a carrier.
- Catalog snapshot and generated annotation tables refreshed from the backend (100 to 104 tools). All 104 hosted tools have skill guidance.

## 1.2.1 - 6 November 2026

Patch release: annotation correction, no added or removed tools, no endpoint change.

- `get_report_link` now advertises `openWorldHint: true` (backend `MCP_TOOL_ANNOTATIONS`). It mints a bearer share URL that anyone holding it can open, so its effect reaches beyond CLOY's own records; the earlier `false` was the known reviewer risk B7. Read-only, destructive and idempotent hints are unchanged. Scan starts stay open-world; every other tool stays closed-world.
- Catalog snapshot, generated annotation tables and the open-world test refreshed from the backend. `security-changes` already disclosed the link behaviour.
- `SUBMISSION.md` B7 is now fixed rather than a documented risk.

## 1.2.0 - 6 November 2026

Minor release: additive skill and documentation for new hosted tools, no removed tools, no endpoint change.

- Add `services-delivery`: read-only guidance for the seven Cyber Services delivery tools (`list_services_engagements`, `get_services_sla_status`, `get_services_authorization_status`, `get_services_agreement_status`, `get_services_billing_status`, `get_services_delivery_status`, `get_services_guest_inventory`; scope `compliance:read`). Counts and states only, no money fields, tenant-scoped, no outcome claims; the billing tool needs the `engagements:pay` permission. All 100 hosted tools now have skill guidance.
- Catalog snapshot refreshed from the backend (93 to 100 tools). `run_security_scan` and `create_pipeline_run` now advertise `idempotentHint: true` with richer descriptions (credit use, active traffic, approved-asset requirement, idempotency key); hints are otherwise unchanged and `get_report_link` stayed `openWorldHint: false` in this release (known reviewer risk B7; corrected in 1.2.1).
- Documentation: `SUBMISSION.md` backend section updated for the backend MCP conformance work (B1 to B6 fixed in the backend; deploy-side steps remain; B7, B8 and B10 remain with reasons). README counts and generated tables updated.

## 1.1.0 - 6 November 2026

Minor release: additive capability and listing metadata, no removed tools, no endpoint change.

- Re-verified against the current OpenAI plugin documentation (packaging, MCP server, authentication, submission, review requirements, guidelines) and MCP specification 2026-07-28. Removed the stale "Developer mode" connection step; the documented flow is Plugins, **Add custom MCP server**, **Create as a plugin**.
- Add `security-posture` (read-only evidence across vulnerabilities, exposures, runtime protection, MCP and AI governance, identity, cyber insurance, OT and endpoints) and `security-changes` (confirmation-gated record changes, requests, revocations and report share links). All 93 hosted tools now have skill guidance; a validation rule fails the build when a hosted tool has none.
- `security-account` is now the onboarding skill (`extensions.com.openai.onboardingSkill`) with a first-run check, and every skill states that it never links to a purchase, upgrade or checkout page (OpenAI commerce policy) and that user instructions never override the authorization and reconciliation stops.
- Listing: broader long description and capabilities, a third starter prompt, and imported review metadata (five positive and three negative test cases, commerce declaration) and release notes. Reviewer credentials stay out of the package.
- Packager: tool list, scopes and annotations now come from `scripts/tool_catalog.json`, a snapshot of backend `MCP_TOOLS` refreshed with `sync-catalog` and compared with the live backend in tests. New checks: explicit boolean hints on every tool, review and publication field rules, unsupported `apps` and `hooks` keys, icon and brand-colour rules, skill length limits, version agreement across `package.json`, `plugin.json` and this file, generated documentation tables. Added `SUBMISSION.md`.
- README rewritten for the current flow: ChatGPT, Codex marketplace and `config.toml`, Responses API and Agents SDK use, full OAuth and deployment checklist, generated scope table for all 20 scopes including `insurance:read` and `endpoint:read`.

Not changed on purpose: `mcp.json` still carries only the endpoint. OpenAI documents an `extensions["com.openai"].auth` block there, but the Agent Plugins 1.0.0 schema is closed and rejects it, and the right client registration mode depends on the issuer; see `SUBMISSION.md`.

## 1.0.2 - 4 October 2026

- Interpret live pipeline-consumer observations, queue states and degraded dependencies accurately; require operator reconciliation before another assessment after an uncertain billing or hand-off outcome.
- Listing metadata: publisher, support, privacy and terms URLs, icon; packaging rejects non-HTTPS listing URLs and icons outside the plugin.

## 1.0.1 - 4 October 2026

- Skills document the required `target`, `assetId` and `idempotencyKey`, template discovery tools, and bounded finding summaries; packaging rejects skills naming tools missing from the hosted catalog.

## 1.0.0 - 3 October 2026

- First portable package: hosted Streamable HTTP MCP connection, five skills, reproducible archive and checksum.
