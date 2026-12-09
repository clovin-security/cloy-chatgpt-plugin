"""Validate and package the hosted security plugin without bundling credentials."""
import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import zipfile
from urllib.parse import urlsplit

import jsonschema
import yaml

ROOT = Path(__file__).resolve().parents[1]
SCHEMAS = Path(__file__).resolve().parent / "schemas"
PLUGIN_SCHEMA = "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json"
MCP_SCHEMA = "https://agent-plugins.org/schemas/1.0.0/mcp.schema.json"
# WHATWG URL parsers read any host whose last label is numeric as IPv4 (127.1, 0x7f.1, 127.0x.0x.1).
NUMERIC_LABEL = re.compile(r"0x[0-9a-f]*|\d+")
SKILLS = ("security-run", "security-results", "security-cancel", "security-account", "security-monitoring",
          "security-posture", "security-changes", "services-delivery", "security-workers", "security-data",
          "security-resilience", "security-context")
CATALOG_PATH = Path(__file__).resolve().parent / "tool_catalog.json"
BACKEND_CATALOG_MODULE = "api/services/integrations/mcp/catalog/mcpConstants.py"
REQUIRED_HINTS = ("readOnlyHint", "destructiveHint", "openWorldHint")


def loadCatalog():
    """Snapshot of the hosted catalog (name -> title, scopes, annotations); refresh with `sync-catalog`."""
    return json.loads(CATALOG_PATH.read_text())["tools"]


# Hosted catalog from backend mcpConstants.MCP_TOOLS; skills must not name any other tool.
KNOWN_TOOLS = frozenset(loadCatalog())
TOOL_REFERENCE = re.compile(r"`([a-z]+(?:_[a-z]+)+)`")
# OpenAI directory submission limits for extensions["com.openai"].interface.
INTERFACE_LIMITS = {"displayName": 30, "shortDescription": 30, "developerName": 80, "longDescription": 4000}
CATEGORIES = frozenset(("Productivity", "Creativity", "Developer Tools", "Business & Operations", "Data & Analytics",
                        "Communication", "Education & Research", "Security", "Finance", "Healthcare", "Travel",
                        "Entertainment", "Other"))
URL_FIELDS = ("websiteURL", "supportURL", "privacyPolicyURL", "termsOfServiceURL")
IMAGE_FIELDS = ("logo", "logoDark", "composerIcon", "composerIconDark")
OPENAI_EXTENSION_KEYS = frozenset(("interface", "onboardingSkill", "review", "publication", "id"))
# ZIP uploads reject registered-server mappings and lifecycle hooks; credentials never ship in metadata.
UNSUPPORTED_EXTENSION_KEYS = {"apps": "app references (apps/.app.json) cannot be submitted in a plugin ZIP",
                              "hooks": "plugins with lifecycle hooks are not eligible for the public directory"}
FORBIDDEN_REVIEW_KEYS = frozenset(("test_credentials", "reviewer_instructions", "credentials", "password"))
REVIEW_POSITIVE_CASES, REVIEW_NEGATIVE_CASES = 5, 3
ZIP_TIMESTAMP = (2026, 11, 6, 0, 0, 0)
SCOPE_LABELS = {
    "agents:execute": "Start a security scan on an approved asset",
    "agents:read": "Personas, agent results, capabilities, OT security posture, enforcement status",
    "assets:read": "Approved and discovered assets",
    "billing:read": "Subscription status and entry-cost quotes",
    "compliance:read": "Compliance posture",
    "endpoint:read": "Sensor-enrolled endpoint fleet posture",
    "exposures:read": "Attack-surface and CTEM exposures",
    "exposures:write": "File a CTEM remediation approval request",
    "findings:read": "Findings and prioritized vulnerabilities",
    "findings:write": "Change vulnerability state, link existing tickets",
    "gateway:read": "AI gateway, MCP governance and AI governance posture",
    "identity:read": "Agent identity, credential leases and delegation",
    "identity:write": "Revoke credential leases and agent delegations",
    "insurance:read": "Cyber-insurance readiness evidence",
    "pipeline:read": "Run status, results, history, metrics and CI/CD metadata",
    "pipeline:write": "Cancel a run (and the legacy run start)",
    "rasp:read": "Runtime protection and MCP server registry",
    "rasp:write": "Resolve or reopen runtime alerts, draft policies, request MCP quarantine",
    "reports:read": "Report summaries, report content and expiring share links",
    "vulnerabilities:read": "Vulnerability assessment data",
}
# Why each state-changing tool carries its hints (read-only tools use the generic text below).
WRITE_JUSTIFICATIONS = {
    "invoke_worker": "Dispatches one tenant worker through the durable execution path, so a started run cannot be "
                     "recalled (destructive). Every gate applies: worker lifecycle, budget and shift, tier persona map, "
                     "run quota and the tenant autonomy dial (monitor observes, hitl queues an approval, auto "
                     "dispatches). Context can never override tenant, user, tier or credentials. Closed-world: acts "
                     "only on CLOY's own worker.",
    "ack_worker_inbox": "Marks one durable-inbox message consumed; exactly one concurrent ack wins and repeats report "
                        "already_acked, so it is idempotent. Touches only CLOY's own inbox record in the caller's "
                        "tenant and agent scope; ids outside it answer not_found without leaking existence.",
    "provision_channel_thread": "Idempotently creates or links one channel-thread binding for Slack, Teams or email "
                                "and an empty memory namespace (memory stays disabled until enabled). Additive and "
                                "repeatable: nothing is deleted, no message is sent to a channel. Records in CLOY only; "
                                "an optional agent link is validated against the caller's tenant.",
    "run_security_scan": "Starts a stateful scan job and debits credits; a dispatched run cannot be recalled, so it is "
                         "flagged destructive. Sends active test traffic to the administrator-approved target, "
                         "so open-world. Target, persona and limits must match a signed approval; idempotencyKey "
                         "prevents a second run.",
    "create_pipeline_run": "Legacy CI/CD scan start with the same effects as run_security_scan: queues a job, debits "
                           "credits, sends test traffic to the approved target; same approval and idempotency rules.",
    "cancel_pipeline_run": "Changes a run's lifecycle state. A cancelled run cannot be resumed (destructive). Acts only "
                           "on CLOY's own run record.",
    "get_report_link": "Persists a share record and returns a new bearer token on every call, so not read-only. "
                       "Additive and expiry-bounded (60-3600 s); nothing is deleted or sent to a recipient. Open-world: "
                       "anyone holding the link can view that one report until it expires.",
    "transition_vulnerability_state": "Replaces a vulnerability's lifecycle status and appends history in CLOY "
                                      "records only; treated as hard to reverse. Closing, suppressing or accepting "
                                      "risk needs an administrator.",
    "link_vulnerability_ticket": "Additive: records a link to an existing external ticket in CLOY. Never creates or "
                                 "edits the ticket and overwrites nothing.",
    "request_ctem_remediation": "Additive: files a pending approval for a person. Nothing is executed or approved.",
    "update_rasp_alert_status": "Resolves or reopens a runtime alert, which changes the open queue and alert-driven "
                                "tuning; suppress and false-positive are deliberately unavailable. CLOY records only.",
    "propose_rasp_policy": "Additive: creates a disabled draft policy for a person to review. Never enabled, never "
                           "enforced, existing policies untouched; idempotencyKey returns the original draft.",
    "quarantine_mcp_server": "Additive: files a pending quarantine request in the change-approval queue. Quarantines "
                             "nothing until a second person approves and an admin applies it.",
    "revoke_identity_lease": "Immediately and irreversibly revokes one credential lease. Requires confirm=true and "
                             "is durably audited.",
    "revoke_agent_delegation": "Immediately and irreversibly revokes an agent's delegation grants with descendant "
                               "fan-out and a revocation broadcast. Requires confirm=true and is durably audited.",
}
READ_JUSTIFICATIONS = {
    "estimate_security_run_cost": "Computes a quote; reserves no credits and writes nothing.",
    "simulate_rasp_ai_policy": "Dry run over recorded calls; saves and enforces nothing.",
    "simulate_mcp_policy": "Dry run over recorded calls; saves and enforces nothing.",
    "get_endpoint_remediation_guidance": "Returns propose-only guidance text; nothing is applied to any device.",
}
GENERIC_READ_JUSTIFICATION = "Reads the connected workspace's CLOY records only; creates, changes and sends nothing."
BLOCK_MARKER = "<!-- {kind} GENERATED:{name} -->"


def validateCatalog(catalog):
    """Every hosted tool must carry explicit boolean hints (OpenAI reviews them) that are internally consistent."""
    if not isinstance(catalog, dict) or not catalog:
        raise ValueError("Tool catalog snapshot is empty")
    for name, entry in sorted(catalog.items()):
        annotations = entry.get("annotations", {})
        if any(not isinstance(annotations.get(hint), bool) for hint in REQUIRED_HINTS):
            raise ValueError(f"Tool {name} must set readOnlyHint, destructiveHint and openWorldHint to booleans")
        if annotations["readOnlyHint"] and annotations["destructiveHint"]:
            raise ValueError(f"Tool {name} cannot be both read-only and destructive")
        if not entry.get("scopes") or any(scope not in SCOPE_LABELS for scope in entry["scopes"]):
            raise ValueError(f"Tool {name} has a scope without a documented purpose")
    return catalog


def backendCatalog(backend=None):
    """Hosted catalog read by importing the backend module in a child process; None when unavailable."""
    backend = Path(backend or os.environ.get("CLOY_BACKEND_DIR") or ROOT.parents[4] / "backend")
    if not (backend / BACKEND_CATALOG_MODULE).is_file():
        return None
    program = (
        "import json, sys\n"
        "sys.path.insert(0, sys.argv[1])\n"
        "from api.services.integrations.mcp.catalog import mcpConstants as c\n"
        "out = {t['name']: {'title': t['title'], 'scopes': list(t.get('requiredScopes') or [t['requiredScope']]),\n"
        "                   'annotations': {k: t['annotations'][k] for k in "
        "('readOnlyHint', 'destructiveHint', 'idempotentHint', 'openWorldHint')}} for t in c.MCP_TOOLS}\n"
        "print('CATALOG_JSON:' + json.dumps(out, sort_keys=True))\n")
    try:
        done = subprocess.run([sys.executable, "-c", program, str(backend)], cwd=backend, capture_output=True,
                              text=True, timeout=120, env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
    except (OSError, subprocess.SubprocessError):
        return None
    lines = [line for line in done.stdout.splitlines() if line.startswith("CATALOG_JSON:")]
    return json.loads(lines[-1][len("CATALOG_JSON:"):]) if done.returncode == 0 and lines else None


def syncCatalog(backend=None):
    catalog = backendCatalog(backend)
    if catalog is None:
        raise ValueError("Backend catalog unavailable; set CLOY_BACKEND_DIR to a CLOY backend checkout")
    validateCatalog(catalog)
    CATALOG_PATH.write_text(json.dumps({"source": BACKEND_CATALOG_MODULE, "tools": catalog}, indent=1, sort_keys=True)
                            + "\n")
    return len(catalog)


def backendContractFacts(backend=None):
    """Raw tool contracts read by importing the backend in a child process; None when unavailable."""
    backend = Path(backend or os.environ.get("CLOY_BACKEND_DIR") or ROOT.parents[4] / "backend")
    if not (backend / BACKEND_CATALOG_MODULE).is_file():
        return None
    program = (
        "import json, sys\n"
        "sys.path.insert(0, sys.argv[1])\n"
        "from api.services.integrations.mcp.catalog import mcpConstants as c\n"
        "from api.services.integrations.mcp.catalog.mcpOutputSchemas import allOutputSchemas\n"
        "from api.services.integrations.mcp.server import mcpServerService as server\n"
        "from integrations.security.mcpTokenManager import VALID_SCOPES\n"
        "schemas = allOutputSchemas()\n"
        "tools = [{'name': t['name'], 'title': t.get('title'), 'annotations': t.get('annotations'),\n"
        "          'requiredScope': t.get('requiredScope'), 'requiredScopes': t.get('requiredScopes'),\n"
        "          'securitySchemes': t.get('securitySchemes'), 'outputSchema': schemas.get(t['name']),\n"
        "          'advertisedOutputSchema': server._toolDescriptor(t).get('outputSchema')} for t in c.MCP_TOOLS]\n"
        "print('CONTRACT_JSON:' + json.dumps({'tools': tools, 'validScopes': sorted(VALID_SCOPES),\n"
        "                                     'schemaNames': sorted(schemas)}))\n")
    try:
        done = subprocess.run([sys.executable, "-c", program, str(backend)], cwd=backend, capture_output=True,
                              text=True, timeout=180, env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
    except (OSError, subprocess.SubprocessError):
        return None
    lines = [line for line in done.stdout.splitlines() if line.startswith("CONTRACT_JSON:")]
    return json.loads(lines[-1][len("CONTRACT_JSON:"):]) if done.returncode == 0 and lines else None


def contractProblems(facts):
    """Violations of the per-tool contract the directory review reads: schema, hints, title, scopes."""
    problems = []
    valid = set(facts["validScopes"])
    names = [tool["name"] for tool in facts["tools"]]
    problems += ["duplicate tool name " + name for name in sorted({n for n in names if names.count(n) > 1})]
    problems += ["output schema without a tool: " + name for name in sorted(set(facts["schemaNames"]) - set(names))]
    for tool in facts["tools"]:
        name, schema = tool["name"], tool["outputSchema"]
        if not isinstance(schema, dict):
            problems.append(f"{name}: no outputSchema")
        else:
            try:
                jsonschema.Draft202012Validator.check_schema(schema)
            except jsonschema.SchemaError as exc:
                problems.append(f"{name}: outputSchema is not valid JSON Schema 2020-12 ({exc.message})")
            if tool["advertisedOutputSchema"] != schema:
                problems.append(f"{name}: tools/list does not advertise the declared outputSchema")
        hints = tool["annotations"] or {}
        problems += [f"{name}: annotation {hint} is not an explicit boolean"
                     for hint in (*REQUIRED_HINTS, "idempotentHint") if not isinstance(hints.get(hint), bool)]
        if not isinstance(tool["title"], str) or not tool["title"].strip():
            problems.append(f"{name}: title missing")
        scopes = list(tool["requiredScopes"] or [tool["requiredScope"]])
        problems += [f"{name}: scope {scope!r} is not a valid MCP token scope" for scope in scopes if scope not in valid]
        if tool["requiredScope"] not in valid:
            problems.append(f"{name}: requiredScope {tool['requiredScope']!r} is not a valid MCP token scope")
        if [s for scheme in tool["securitySchemes"] or [] for s in scheme.get("scopes", [])] != scopes:
            problems.append(f"{name}: securitySchemes scopes differ from the required scopes")
    return problems


def verifyBackendContract(backend=None):
    """Contract check for every hosted tool; returns (tool count, problems) or None without a backend checkout."""
    facts = backendContractFacts(backend)
    return None if facts is None else (len(facts["tools"]), contractProblems(facts))


def renderBlocks(catalog=None):
    """Generated Markdown tables, derived only from the catalog snapshot, keyed by block name."""
    catalog = validateCatalog(catalog or loadCatalog())
    rows = ["| Tool | Scope | readOnlyHint | destructiveHint | openWorldHint | Justification |",
            "|---|---|---|---|---|---|"]
    for name, entry in sorted(catalog.items()):
        hints = entry["annotations"]
        text = (READ_JUSTIFICATIONS.get(name, GENERIC_READ_JUSTIFICATION) if hints["readOnlyHint"]
                else WRITE_JUSTIFICATIONS.get(name, ""))
        rows.append("| `%s` | %s | %s | %s | %s | %s |" % (
            name, " + ".join(f"`{scope}`" for scope in entry["scopes"]), *(str(hints[k]).lower() for k in REQUIRED_HINTS),
            text))
    missing = (set(WRITE_JUSTIFICATIONS) | set(READ_JUSTIFICATIONS)) - set(catalog)
    stale = {n for n, e in catalog.items() if not e["annotations"]["readOnlyHint"]} - set(WRITE_JUSTIFICATIONS)
    if missing or stale:
        raise ValueError("Justification text out of date: unknown %s, undocumented writes %s"
                         % (sorted(missing), sorted(stale)))
    # One row per scope counts every tool that needs it, including tools that need further scopes as well;
    # combinations of several scopes get their own rows below.
    needing = {}
    combos = {}
    for name, entry in catalog.items():
        for scope in entry["scopes"]:
            needing.setdefault(scope, []).append(name)
        if len(entry["scopes"]) > 1:
            combos.setdefault(tuple(sorted(entry["scopes"])), []).append(name)
    scopes = ["| Scope | Access | Purpose | Tools needing it |", "|---|---|---|---|"]
    for scope in sorted(needing):
        flags = [not catalog[n]["annotations"]["readOnlyHint"] for n in needing[scope]]
        access = "state-changing" if all(flags) else "read, includes state-changing tools" if any(flags) else "read"
        extra = [n for n in needing[scope] if len(catalog[n]["scopes"]) > 1]
        count = "%d" % len(needing[scope]) + (" (%d of them also need other scopes, see below)" % len(extra) if extra else "")
        scopes.append("| `%s` | %s | %s | %s |" % (scope, access, SCOPE_LABELS[scope], count))
    for key in sorted(combos):
        scopes.append("| %s | read | Needs all of: %s | %d |" % (
            " + ".join(f"`{scope}`" for scope in key), ", ".join(SCOPE_LABELS[scope] for scope in key), len(combos[key])))
    return {"annotations": "\n".join(rows), "scopes": "\n".join(scopes)}


def blockSpan(text, name):
    begin, end = BLOCK_MARKER.format(kind="BEGIN", name=name), BLOCK_MARKER.format(kind="END", name=name)
    start = text.find(begin)
    stop = text.find(end)
    if start < 0 or stop < start:
        raise ValueError(f"Generated block markers missing: {name}")
    return start + len(begin), stop


def applyBlocks(text, blocks, names):
    for name in names:
        start, stop = blockSpan(text, name)
        text = text[:start] + "\n" + blocks[name] + "\n" + text[stop:]
    return text


GENERATED_DOCS = {"README.md": ("scopes",), "SUBMISSION.md": ("annotations", "scopes")}


def checkGeneratedDocs(root, blocks):
    for filename, names in GENERATED_DOCS.items():
        text = (Path(root) / filename).read_text()
        if applyBlocks(text, blocks, names) != text:
            raise ValueError(f"{filename} generated tables are out of date; run `docs`")


def writeGeneratedDocs(root=ROOT):
    blocks = renderBlocks()
    for filename, names in GENERATED_DOCS.items():
        path = Path(root) / filename
        path.write_text(applyBlocks(path.read_text(), blocks, names))


def interfaceOf(manifest):
    interface = manifest.get("extensions", {}).get("com.openai", {}).get("interface", {})
    if not isinstance(interface, dict):
        raise ValueError("OpenAI interface metadata must be an object")
    return interface


def checkMembers(root, files):
    for path in files:
        relative = path.relative_to(root)
        if not path.is_file() or any((root / Path(*relative.parts[:index])).is_symlink()
                                    for index in range(1, len(relative.parts) + 1)):
            raise ValueError("Missing or unsafe package member: " + str(relative))
    return files


def imagePaths(root):
    interface = interfaceOf(json.loads((root / "plugin.json").read_text()))
    paths = set()
    for field in IMAGE_FIELDS:
        value = interface.get(field)
        if value is None:
            continue
        if not isinstance(value, str) or not value.startswith("./") or ".." in Path(value).parts:
            raise ValueError(f"Interface {field} must be a ./ path inside the plugin")
        paths.add(root / value[2:])
    return checkMembers(root, sorted(paths))


def packageFiles(root):
    root = Path(root)
    files = [root / name for name in ("plugin.json", "mcp.json", "README.md")]
    files.extend(root / "skills" / name / "SKILL.md" for name in SKILLS)
    checkMembers(root, files)
    return files + imagePaths(root)


def validateInterface(root, manifest):
    interface = interfaceOf(manifest)
    for field, limit in INTERFACE_LIMITS.items():
        value = interface.get(field)
        if not isinstance(value, str) or not value.strip() or len(value) > limit:
            raise ValueError(f"Interface {field} must be 1 to {limit} characters")
    if interface.get("category") not in CATEGORIES:
        raise ValueError("Interface category must be an OpenAI directory category")
    # Names, subtitles and developer names are single-line text; directory rules also bar a trailing product word.
    if any("\n" in interface[field] for field in ("displayName", "shortDescription", "developerName")):
        raise ValueError("Interface displayName, shortDescription and developerName must be single-line")
    if re.search(r"\b(MCP|MCP Server|Plugin)\s*$", interface["displayName"], re.IGNORECASE):
        raise ValueError("Interface displayName must not end with MCP, MCP Server or Plugin")
    prompts = interface.get("defaultPrompt", [])
    prompts = [prompts] if isinstance(prompts, str) else prompts
    if (not isinstance(prompts, list) or len(prompts) > 3 or len(set(map(str, prompts))) != len(prompts)
            or any(not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 128 or "\n" in prompt
                   for prompt in prompts)):
        raise ValueError("Interface defaultPrompt allows three unique one-line prompts of 128 characters")
    if any(re.search(r"(^|\s)@\w", prompt) for prompt in prompts):
        raise ValueError("Interface defaultPrompt must not contain an @mention")
    capabilities = interface.get("capabilities", [])
    if (not isinstance(capabilities, list) or len(capabilities) > 20
            or any(not isinstance(item, str) or not item.strip() or len(item) > 120 or "\n" in item
                   for item in capabilities)):
        raise ValueError("Interface capabilities allow 20 labels of 120 characters")
    # Both icons are required for a distributable package (Codex validation) and the dashboard icon check.
    if not interface.get("logo") or not interface.get("composerIcon"):
        raise ValueError("Interface logo and composerIcon are required")
    for field, background, floor in (("brandColor", (255, 255, 255), 2.0), ("brandColorDark", (33, 33, 33), 2.0)):
        if field in interface and contrast(interface[field], background) < floor:
            raise ValueError(f"Interface {field} must be #RRGGBB with at least 2:1 contrast")
    # Review of an attached MCP server requires all four listing URLs.
    for field in URL_FIELDS:
        value = interface.get(field)
        if (not isinstance(value, str) or urlsplit(value).scheme != "https"
                or not urlsplit(value).hostname or len(value) > 1024):
            raise ValueError(f"Interface {field} must be an HTTPS URL")
    for path in imagePaths(root):
        data = path.read_bytes()
        if len(data) > 5 * 1024 * 1024 or data[:8] != b"\x89PNG\r\n\x1a\n" or data[12:16] != b"IHDR":
            raise ValueError("Interface images must be PNG files of at most 5 MiB")
        width, height = int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")
        if width != height or not 48 <= width <= 4096:
            raise ValueError("Interface images must be square and 48 to 4096 pixels")


def contrast(color, background):
    """WCAG contrast ratio of a #RRGGBB color against an RGB background; 0 when malformed."""
    if not isinstance(color, str) or not re.fullmatch(r"#[0-9A-Fa-f]{6}", color):
        return 0.0

    def luminance(rgb):
        channels = [value / 255 for value in rgb]
        linear = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
        return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]

    light, dark = sorted((luminance(tuple(int(color[i:i + 2], 16) for i in (1, 3, 5))), luminance(background)),
                         reverse=True)
    return (light + 0.05) / (dark + 0.05)


def singleLine(value, limit):
    return isinstance(value, str) and bool(value.strip()) and len(value) <= limit and "\n" not in value


def containsKey(value, forbidden):
    if isinstance(value, dict):
        return any(key in forbidden or containsKey(item, forbidden) for key, item in value.items())
    if isinstance(value, list):
        return any(containsKey(item, forbidden) for item in value)
    return False


def validateReviewCases(review):
    """Review materials imported with the ZIP: exactly five positive and three negative cases, no secrets."""
    if not isinstance(review, dict):
        raise ValueError("review must be an object")
    if containsKey(review, FORBIDDEN_REVIEW_KEYS):
        raise ValueError("review must not carry credentials or reviewer instructions; enter them in the portal")
    cases = review.get("test_cases", {})
    positive, negative = cases.get("positive", []), cases.get("negative", [])
    if len(positive) != REVIEW_POSITIVE_CASES or len(negative) != REVIEW_NEGATIVE_CASES:
        raise ValueError("review needs exactly %d positive and %d negative test cases"
                         % (REVIEW_POSITIVE_CASES, REVIEW_NEGATIVE_CASES))
    for case in positive:
        if any(not isinstance(case.get(key), str) or not case[key].strip() or len(case[key]) > 4000
               for key in ("description", "prompt", "tools_triggered", "expected_behavior")):
            raise ValueError("Positive review cases need description, prompt, tools_triggered, expected_behavior")
        tools = {name.strip() for name in case["tools_triggered"].split(",")}
        if not tools or tools - KNOWN_TOOLS:
            raise ValueError("Review case names an unknown tool: " + ", ".join(sorted(tools - KNOWN_TOOLS)))
    for case in negative:
        if any(not isinstance(case.get(key), str) or not case[key].strip() for key in ("description", "prompt")):
            raise ValueError("Negative review cases need description and prompt")
    if len({case["prompt"] for case in positive + negative}) != len(positive + negative):
        raise ValueError("Review prompts must be unique")
    if "demo_recording_url" in review:
        url = urlsplit(review["demo_recording_url"])
        if url.scheme != "https" or not url.hostname or url.username or url.password:
            raise ValueError("review demo_recording_url must be a credential-free HTTPS URL")
    if "commerce" in review and not isinstance(review["commerce"], bool):
        raise ValueError("review commerce must be a boolean")
    if review.get("commerce") is False and not singleLine(review.get("commerce_description"), 1000):
        raise ValueError("review needs a commerce_description when commerce is false")


def validatePublication(publication):
    if not isinstance(publication, dict):
        raise ValueError("publication must be an object")
    countries = publication.get("countries")
    if countries is not None and (not isinstance(countries, list)
                                  or any(not isinstance(c, str) or not re.fullmatch(r"[A-Z]{2}", c) for c in countries)):
        raise ValueError("publication countries must be uppercase two-letter codes")
    if not isinstance(publication.get("release_notes"), str) or not publication["release_notes"].strip():
        raise ValueError("publication release_notes are required for a submission")
    for locale, text in (publication.get("translations") or {}).items():
        if not locale or not isinstance(text, dict):
            raise ValueError("publication translations map locales to objects")
        if text.get("subtitle") is not None and not singleLine(text["subtitle"], 30):
            raise ValueError("translated subtitles are one line of at most 30 characters")
        if text.get("description") is not None and (not isinstance(text["description"], str)
                                                    or not text["description"].strip() or len(text["description"]) > 4000):
            raise ValueError("translated descriptions are 1 to 4000 characters")


def validateExtension(root, manifest):
    extension = manifest.get("extensions", {}).get("com.openai", {})
    for key, reason in UNSUPPORTED_EXTENSION_KEYS.items():
        if key in extension:
            raise ValueError(f"extensions.com.openai.{key} is not allowed: {reason}")
    unknown = set(extension) - OPENAI_EXTENSION_KEYS
    if unknown:
        raise ValueError("Unknown OpenAI extension field: " + ", ".join(sorted(unknown)))
    onboarding = extension.get("onboardingSkill")
    if onboarding is not None:
        target = Path(onboarding) if isinstance(onboarding, str) else None
        if (target is None or not onboarding.startswith("./") or len(target.parts) != 3
                or target.parts[0] != "skills" or target.parts[1] not in SKILLS or target.name != "SKILL.md"):
            raise ValueError("onboardingSkill must be ./skills/<packaged skill>/SKILL.md")
    if "review" in extension:
        validateReviewCases(extension["review"])
    if "publication" in extension:
        validatePublication(extension["publication"])


def validateEndpoint(endpoint):
    parsed = urlsplit(endpoint)
    if (parsed.scheme != "https" or not parsed.hostname or parsed.username or
            parsed.password or parsed.query or parsed.fragment or
            parsed.path.rstrip("/") != "/api/v1/mcp"):
        raise ValueError("Endpoint must be a credential-free HTTPS URL ending /api/v1/mcp")
    host = parsed.hostname.lower()
    if host in {"localhost", "metadata.google.internal"} or host.endswith((".local", ".localhost", ".internal")):
        raise ValueError("Endpoint must use a public host")
    # IP literals have too many private encodings to vet, and OAuth discovery
    # and OpenAI domain verification both need a DNS name.
    if ":" in host or NUMERIC_LABEL.fullmatch(host.rsplit(".", 1)[-1]):
        raise ValueError("Endpoint must use a public DNS hostname, not an IP address")
    if "." not in host or any(not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]*[a-z0-9])?", part) for part in host.split(".")):
        raise ValueError("Endpoint must use a valid public hostname")
    try:
        parsed.port
    except ValueError as exc:
        raise ValueError("Endpoint port is invalid") from exc
    return endpoint.rstrip("/")


def validatePackage(root=ROOT):
    root = Path(root)
    packageFiles(root)
    manifest = json.loads((root / "plugin.json").read_text())
    mcp = json.loads((root / "mcp.json").read_text())
    for document, name in ((manifest, "plugin"), (mcp, "mcp")):
        schema = json.loads((SCHEMAS / f"{name}.schema.json").read_text())
        try:
            jsonschema.Draft202012Validator(schema).validate(document)
        except jsonschema.ValidationError as exc:
            raise ValueError(f"Invalid portable {name} schema") from exc
    if manifest.get("$schema") != PLUGIN_SCHEMA or manifest.get("name") != "cloy-security":
        raise ValueError("Invalid portable plugin identity")
    version = manifest.get("version", "")
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise ValueError("Plugin version must be a semantic version")
    description = manifest.get("description")
    if not isinstance(description, str) or not description.strip() or len(description) > 1024:
        raise ValueError("Plugin description is required and at most 1024 characters")
    author = manifest.get("author", {})
    if not singleLine(author.get("name"), 120):
        raise ValueError("Plugin author.name is required (Codex format) and at most 120 characters")
    validateInterface(root, manifest)
    validateExtension(root, manifest)
    validateRelease(root, version)
    catalog = validateCatalog(loadCatalog())
    server = mcp.get("mcpServers", {}).get("cloy-security", {})
    if set(mcp["mcpServers"]) != {"cloy-security"}:
        raise ValueError("Only the reviewed security server may be packaged")
    if mcp.get("$schema") != MCP_SCHEMA or server.get("type") != "streamable-http":
        raise ValueError("Invalid portable MCP transport")
    if set(server) != {"type", "url"}:
        raise ValueError("MCP configuration must not bundle headers or credentials")
    validateEndpoint(server["url"])
    referenced = set()
    for name in SKILLS:
        skill = root / "skills" / name / "SKILL.md"
        body = skill.read_text()
        block = re.match(r"\A---\r?\n(.*?)\r?\n---(?:\r?\n|\Z)", body, re.DOTALL)
        try:
            metadata = yaml.safe_load(block.group(1)) if block else None
        except yaml.YAMLError as exc:
            raise ValueError(f"Invalid skill frontmatter: {name}") from exc
        if (not isinstance(metadata, dict) or metadata.get("name") != name
                or not isinstance(metadata.get("description"), str) or not metadata["description"].strip()):
            raise ValueError(f"Invalid skill metadata: {name}")
        if len(metadata["description"]) > 1024 or len(f"{manifest['name']}:{name}") > 64:
            raise ValueError(f"Skill description or identity too long: {name}")
        if not body[block.end():].strip():
            raise ValueError(f"Skill instructions must not be empty: {name}")
        unknown = set(TOOL_REFERENCE.findall(body)) - KNOWN_TOOLS
        if unknown:
            raise ValueError(f"Unknown MCP tool reference in {name}: " + ", ".join(sorted(unknown)))
        referenced.update(TOOL_REFERENCE.findall(body))
    # Every hosted tool needs workflow guidance, so a backend tool added without a skill update fails here.
    uncovered = set(catalog) - referenced
    if uncovered:
        raise ValueError("No skill covers hosted tools: " + ", ".join(sorted(uncovered)))
    checkGeneratedDocs(root, renderBlocks(catalog))
    return manifest, mcp


def validateRelease(root, version):
    """package.json, the changelog and the manifest must describe the same release."""
    package = json.loads((root / "package.json").read_text())
    if package.get("version") != version:
        raise ValueError("package.json version must match plugin.json")
    changelog = (root / "CHANGELOG.md").read_text()
    heading = re.search(r"^## (\d+\.\d+\.\d+) ", changelog, re.MULTILINE)
    if not heading or heading.group(1) != version:
        raise ValueError("CHANGELOG.md must start with an entry for the current version")
    if not (root / "SUBMISSION.md").is_file():
        raise ValueError("SUBMISSION.md is required")


def buildPackage(output, endpoint=None, root=ROOT):
    root = Path(root)
    manifest, mcp = validatePackage(root)
    if endpoint:
        mcp = copy.deepcopy(mcp)
        mcp["mcpServers"]["cloy-security"]["url"] = validateEndpoint(endpoint)
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    archive = output / f"cloy-security-{manifest['version']}.zip"
    entries = {"plugin.json": json.dumps(manifest, indent=2) + "\n",
               "mcp.json": json.dumps(mcp, indent=2) + "\n",
               "README.md": (root / "README.md").read_text()}
    for name in SKILLS:
        skill = root / "skills" / name / "SKILL.md"
        entries[skill.relative_to(root).as_posix()] = skill.read_text()
    for image in imagePaths(root):
        entries[image.relative_to(root).as_posix()] = image.read_bytes()
    # A fixed timestamp and allowlisted members produce reproducible, secret-free releases.
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as bundle:
        for name, content in sorted(entries.items()):
            info = zipfile.ZipInfo(name, ZIP_TIMESTAMP)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            bundle.writestr(info, content)
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    archive.with_suffix(".zip.sha256").write_text(f"{digest}  {archive.name}\n")
    return archive


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("validate", "build", "sync-catalog", "docs", "verify-backend"))
    parser.add_argument("--endpoint", default=os.getenv("CLOY_MCP_PUBLIC_URL"))
    parser.add_argument("--output", default=str(ROOT / "dist"))
    args = parser.parse_args()
    try:
        if args.action == "validate":
            validatePackage()
            if args.endpoint:
                validateEndpoint(args.endpoint)
            print("Portable security plugin validation passed")
        elif args.action == "sync-catalog":
            print(f"Catalog snapshot refreshed: {syncCatalog()} tools")
        elif args.action == "verify-backend":
            result = verifyBackendContract()
            if result is None:
                parser.exit(2, "Backend unavailable: set CLOY_BACKEND_DIR to a CLOY backend checkout\n")
            count, problems = result
            if problems:
                parser.exit(1, "Backend contract problems (%d tools):\n  %s\n" % (count, "\n  ".join(problems)))
            print(f"Backend contract verified for {count} tools: outputSchema (JSON Schema 2020-12), explicit "
                  "annotation booleans, title and valid token scopes")
        elif args.action == "docs":
            writeGeneratedDocs()
            print("Generated documentation tables refreshed")
        else:
            print(buildPackage(args.output, args.endpoint))
    except (ValueError, OSError, KeyError, json.JSONDecodeError) as exc:
        parser.exit(1, f"Plugin packaging failed: {exc}\n")


if __name__ == "__main__":
    main()
