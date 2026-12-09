import ast
import copy
import hashlib
import importlib.util
import json
import os
import shutil
from pathlib import Path
import tempfile
import unittest
import zipfile

spec = importlib.util.spec_from_file_location("package_plugin", Path(__file__).resolve().parents[1] / "scripts/package_plugin.py")
package = importlib.util.module_from_spec(spec)
spec.loader.exec_module(package)


def backendToolNames():
    """Tool names in backend MCP_TOOLS, parsed without importing the backend; None when no checkout exists."""
    backend = Path(os.environ.get("CLOY_BACKEND_DIR") or package.ROOT.parents[4] / "backend")
    path = backend / "api/services/integrations/mcp/catalog/mcpConstants.py"
    if not path.is_file():
        return None
    names = set()
    for node in ast.parse(path.read_text()).body:
        value = None
        if isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            if any(isinstance(target, ast.Name) and target.id == "MCP_TOOLS" for target in targets):
                value = node.value
        elif (isinstance(node, ast.Expr) and isinstance(node.value, ast.Call)
              and isinstance(node.value.func, ast.Attribute) and node.value.func.attr == "extend"
              and isinstance(node.value.func.value, ast.Name) and node.value.func.value.id == "MCP_TOOLS"):
            value = node.value.args[0]
        if value is not None:
            names.update(tool["name"] for tool in ast.literal_eval(value))
    return names


class PackageTests(unittest.TestCase):
    def test_source_contract(self):
        manifest, mcp = package.validatePackage()
        self.assertEqual(mcp["mcpServers"]["cloy-security"]["type"], "streamable-http")
        # One release identity: manifest, package.json and the newest changelog entry agree; the version is not pinned here.
        self.assertEqual(json.loads((package.ROOT / "package.json").read_text())["version"], manifest["version"])
        self.assertRegex((package.ROOT / "CHANGELOG.md").read_text(), r"(?m)^## %s - " % manifest["version"])
        self.assertIn(manifest["version"], manifest["extensions"]["com.openai"]["publication"]["release_notes"])

    def test_reject_unsafe_endpoints(self):
        for endpoint in ("http://mcp.clovinsec.com/api/v1/mcp", "https://localhost/api/v1/mcp", "https://127.0.0.1/api/v1/mcp", "https://127.1/api/v1/mcp", "https://10.1/api/v1/mcp", "https://192.168.1/api/v1/mcp", "https://0177.0.0.1/api/v1/mcp", "https://0x7f.0.0.1/api/v1/mcp", "https://127.0.0.01/api/v1/mcp", "https://169.254.169.254/api/v1/mcp", "https://[::ffff:10.0.0.1]/api/v1/mcp", "https://127.0x.0x.1/api/v1/mcp", "https://0x.0x.0x.0x/api/v1/mcp", "https://[::127.0.0.1]/api/v1/mcp", "https://[64:ff9b::7f00:1]/api/v1/mcp", "https://8.8.8.8/api/v1/mcp", "https://api.clovinsec.123/api/v1/mcp", "https://user:secret@mcp.clovinsec.com/api/v1/mcp", "https://mcp.clovinsec.com/api/v1/mcp?token=secret", "https://mcp.clovinsec.com/api/v1/mcp#secret", "https://mcp.clovinsec.com/gateway/proxy/mcp", "https://a.internal/api/v1/mcp", "https://a.-bad.com/api/v1/mcp"):
            with self.subTest(endpoint=endpoint), self.assertRaises(ValueError):
                package.validateEndpoint(endpoint)

    def test_public_hostnames_are_accepted(self):
        for endpoint in ("https://mcp.clovinsec.com/api/v1/mcp", "https://api.clovinsec.com/api/v1/mcp", "https://mcp1.example.org:8443/api/v1/mcp/", "https://a1-b.example.co.in/api/v1/mcp"):
            with self.subTest(endpoint=endpoint):
                self.assertEqual(package.validateEndpoint(endpoint), endpoint.rstrip("/"))

    def test_archive_is_reproducible_and_allowlisted(self):
        with tempfile.TemporaryDirectory() as directory:
            archive = package.buildPackage(directory, "https://security.example.org/api/v1/mcp")
            digest = hashlib.sha256(archive.read_bytes()).hexdigest()
            package.buildPackage(directory, "https://security.example.org/api/v1/mcp")
            self.assertEqual(digest, hashlib.sha256(archive.read_bytes()).hexdigest())
            self.assertEqual(digest, archive.with_suffix('.zip.sha256').read_text().split()[0])
            with zipfile.ZipFile(archive) as bundle:
                self.assertEqual(set(bundle.namelist()), {"plugin.json", "mcp.json", "README.md", "assets/logo.png",
                                                          *("skills/%s/SKILL.md" % name for name in package.SKILLS)})
                self.assertEqual(len(package.SKILLS), 12)  # + security-resilience, security-context (2026-11-25)
                self.assertEqual(bundle.read("assets/logo.png"), (package.ROOT / "assets/logo.png").read_bytes())
                mcp = json.loads(bundle.read("mcp.json"))
                self.assertEqual(mcp["mcpServers"]["cloy-security"]["url"], "https://security.example.org/api/v1/mcp")
            self.assertEqual(package.validatePackage()[1]["mcpServers"]["cloy-security"]["url"], "https://mcp.clovinsec.com/api/v1/mcp")

    def test_symlink_member_cannot_exfiltrate_local_file(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / 'plugin'
            shutil.copytree(package.ROOT, root, ignore=shutil.ignore_patterns('dist', '__pycache__'))
            member = root / 'skills/security-run/SKILL.md'
            member.unlink()
            private = Path(directory) / 'private.md'
            private.write_text('must-not-ship')
            member.symlink_to(private)
            with self.assertRaises(ValueError):
                package.buildPackage(Path(directory) / 'output', root=root)

    def test_symlink_skill_directory_cannot_enter_archive(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / 'plugin'
            shutil.copytree(package.ROOT, root, ignore=shutil.ignore_patterns('dist', '__pycache__'))
            outside = Path(directory) / 'skills'
            shutil.move(root / 'skills', outside)
            (root / 'skills').symlink_to(outside, target_is_directory=True)
            with self.assertRaises(ValueError):
                package.buildPackage(Path(directory) / 'output', root=root)

    def test_unvalidated_extra_skill_is_not_shipped(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / 'plugin'
            shutil.copytree(package.ROOT, root, ignore=shutil.ignore_patterns('dist', '__pycache__'))
            extra = root / 'skills/private'
            extra.mkdir()
            (extra / 'SKILL.md').write_text('must-not-ship')
            output = package.buildPackage(Path(directory) / 'output', root=root)
            with zipfile.ZipFile(output) as archive:
                self.assertNotIn('skills/private/SKILL.md', archive.namelist())

    def test_invalid_optional_manifest_fields_fail_before_build(self):
        for author in ('invalid', {'name': 1}, {'name': 'CLOY', 'credential': 'must-not-ship'}):
            with self.subTest(author=author), tempfile.TemporaryDirectory() as directory:
                root = Path(directory) / 'plugin'
                shutil.copytree(package.ROOT, root, ignore=shutil.ignore_patterns('dist', '__pycache__'))
                path = root / 'plugin.json'
                manifest = json.loads(path.read_text())
                manifest['author'] = author
                path.write_text(json.dumps(manifest))
                with self.assertRaises(ValueError):
                    package.buildPackage(Path(directory) / 'output', root=root)
                self.assertFalse((Path(directory) / 'output').exists())

    def test_extra_server_with_headers_cannot_enter_archive(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / 'plugin'
            shutil.copytree(package.ROOT, root, ignore=shutil.ignore_patterns('dist', '__pycache__'))
            path = root / 'mcp.json'
            config = json.loads(path.read_text())
            config['mcpServers']['unreviewed'] = {'type': 'streamable-http', 'url': 'https://example.org/mcp', 'headers': {'Authorization': 'must-not-ship'}}
            path.write_text(json.dumps(config))
            with self.assertRaises(ValueError):
                package.buildPackage(Path(directory) / 'output', root=root)

    def test_metadata_outside_frontmatter_or_unclosed_block_is_rejected(self):
        for body in ('---\nname: security-run\n---\ndescription: outside\n',
                     '---\nname: security-run\ndescription: unclosed\n',
                     '---\nname: security-run\ndescription: [malformed\n---\n'):
            with self.subTest(body=body), tempfile.TemporaryDirectory() as directory:
                root = Path(directory) / 'plugin'
                shutil.copytree(package.ROOT, root, ignore=shutil.ignore_patterns('dist', '__pycache__'))
                (root / 'skills/security-run/SKILL.md').write_text(body)
                with self.assertRaises(ValueError):
                    package.buildPackage(Path(directory) / 'output', root=root)

    def test_frontmatter_description_must_be_nonempty_string(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / 'plugin'
            shutil.copytree(package.ROOT, root, ignore=shutil.ignore_patterns('dist', '__pycache__'))
            (root / 'skills/security-run/SKILL.md').write_text('---\nname: security-run\ndescription: 123\n---\n')
            with self.assertRaises(ValueError):
                package.buildPackage(Path(directory) / 'output', root=root)

    def copyPlugin(self, directory):
        root = Path(directory) / 'plugin'
        shutil.copytree(package.ROOT, root, ignore=shutil.ignore_patterns('dist', '__pycache__'))
        return root

    def editInterface(self, root, **changes):
        path = root / 'plugin.json'
        manifest = json.loads(path.read_text())
        manifest['extensions']['com.openai']['interface'].update(changes)
        path.write_text(json.dumps(manifest))

    def test_directory_listing_limits_are_enforced(self):
        for changes in ({'shortDescription': 'Run security agents on approved assets'}, {'displayName': 'x' * 31},
                        {'category': 'Cybersecurity'}, {'defaultPrompt': ['a', 'b', 'c', 'd']},
                        {'defaultPrompt': ['same', 'same']}, {'privacyPolicyURL': 'http://example.org/privacy'},
                        {'supportURL': 'https:'}, {'capabilities': ['Read', ' ']}):
            with self.subTest(changes=changes), tempfile.TemporaryDirectory() as directory:
                root = self.copyPlugin(directory)
                self.editInterface(root, **changes)
                with self.assertRaises(ValueError):
                    package.validatePackage(root)

    def test_listing_images_must_be_contained_square_png(self):
        for logo in ('../outside.png', 'assets/logo.png', './assets/missing.png', './README.md'):
            with self.subTest(logo=logo), tempfile.TemporaryDirectory() as directory:
                root = self.copyPlugin(directory)
                self.editInterface(root, logo=logo)
                with self.assertRaises(ValueError):
                    package.validatePackage(root)

    def test_repository_marketplace_points_at_this_plugin(self):
        marketplace = package.ROOT.parents[2] / '.agents/plugins/marketplace.json' if len(package.ROOT.parents) > 2 else None
        if marketplace is None or not marketplace.is_file():
            self.skipTest('standalone plugin repository: no parent marketplace catalog')
        catalog = json.loads(marketplace.read_text())
        entry = next(plugin for plugin in catalog['plugins'] if plugin['name'] == 'cloy-security')
        self.assertEqual(entry['source']['source'], 'local')
        self.assertEqual((package.ROOT.parents[2] / entry['source']['path']).resolve(), package.ROOT)
        self.assertEqual(set(entry['policy']), {'installation', 'authentication'})
        self.assertIn(entry['category'], package.CATEGORIES)

    def test_listing_image_requires_png_header_chunk(self):
        with tempfile.TemporaryDirectory() as directory:
            root = self.copyPlugin(directory)
            data = bytearray((root / 'assets/logo.png').read_bytes())
            data[12:16] = b'JUNK'
            (root / 'assets/logo.png').write_bytes(bytes(data))
            with self.assertRaises(ValueError):
                package.validatePackage(root)

    def test_unknown_mcp_tool_reference_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = self.copyPlugin(directory)
            path = root / 'skills/security-monitoring/SKILL.md'
            path.write_text(path.read_text() + '\nUse `get_pipeline_templates` for CI/CD.\n')
            with self.assertRaisesRegex(ValueError, 'get_pipeline_templates'):
                package.validatePackage(root)

    def test_review_listing_urls_are_required(self):
        for field in package.URL_FIELDS:
            with self.subTest(field=field), tempfile.TemporaryDirectory() as directory:
                root = self.copyPlugin(directory)
                path = root / 'plugin.json'
                manifest = json.loads(path.read_text())
                del manifest['extensions']['com.openai']['interface'][field]
                path.write_text(json.dumps(manifest))
                with self.assertRaisesRegex(ValueError, field):
                    package.validatePackage(root)

    def test_uncertain_handoff_blocks_another_assessment(self):
        skills = {name: (package.ROOT / 'skills' / name / 'SKILL.md').read_text()
                  for name in ('security-run', 'security-results', 'security-monitoring')}
        for text in skills.values():
            self.assertIn('reconciliationRequired', text)
            self.assertIn('another assessment', text)
        self.assertIn('do not start another assessment', skills['security-run'])
        self.assertIn('does not override this stop', skills['security-run'])
        for text in skills.values():
            self.assertIn('runtime.error', text)
            self.assertIn('reconciled', text)
        self.assertIn('do not offer to settle it yourself', skills['security-run'])

    def test_known_tools_match_backend_catalog(self):
        names = backendToolNames()
        if names is None:
            self.skipTest('backend checkout not present; set CLOY_BACKEND_DIR to compare')
        self.assertEqual(package.KNOWN_TOOLS, names)

    def test_catalog_snapshot_matches_backend_scopes_and_annotations(self):
        live = package.backendCatalog()
        if live is None:
            self.skipTest('backend catalog not importable; set CLOY_BACKEND_DIR to compare')
        self.assertEqual(package.loadCatalog(), live, 'run `npm run sync-catalog` then `npm run docs`')

    def test_backend_contract_for_every_hosted_tool(self):
        result = package.verifyBackendContract()
        if result is None:
            self.skipTest('backend not importable; set CLOY_BACKEND_DIR to verify')
        count, problems = result
        self.assertEqual(count, len(package.KNOWN_TOOLS))
        self.assertEqual(problems, [])

    def test_contract_check_flags_each_kind_of_defect(self):
        schema = {'type': 'object', 'properties': {}}
        tool = {'name': 'get_x', 'title': 'Get X', 'annotations': {k: False for k in (*package.REQUIRED_HINTS, 'idempotentHint')},
                'requiredScope': 'findings:read', 'requiredScopes': None,
                'securitySchemes': [{'type': 'oauth2', 'scopes': ['findings:read']}],
                'outputSchema': schema, 'advertisedOutputSchema': schema}
        facts = {'tools': [tool], 'validScopes': ['findings:read'], 'schemaNames': ['get_x']}
        self.assertEqual(package.contractProblems(facts), [])
        for change, expected in (
                ({'outputSchema': None, 'advertisedOutputSchema': None}, 'no outputSchema'),
                ({'outputSchema': {'type': 'nope'}, 'advertisedOutputSchema': {'type': 'nope'}}, 'JSON Schema 2020-12'),
                ({'advertisedOutputSchema': None}, 'does not advertise'),
                ({'annotations': {'readOnlyHint': True}}, 'not an explicit boolean'),
                ({'title': ' '}, 'title missing'),
                ({'requiredScope': 'inference:execute'}, 'not a valid MCP token scope'),
                ({'securitySchemes': []}, 'securitySchemes scopes differ')):
            with self.subTest(expected=expected):
                broken = {**facts, 'tools': [{**tool, **change}]}
                self.assertTrue(any(expected in problem for problem in package.contractProblems(broken)))
        orphan = {**facts, 'schemaNames': ['get_x', 'get_y']}
        self.assertTrue(any('get_y' in problem for problem in package.contractProblems(orphan)))

    def test_scope_table_counts_every_tool_that_needs_a_scope(self):
        catalog = package.loadCatalog()
        rows = {}
        for line in package.renderBlocks()['scopes'].splitlines()[2:]:
            cells = [cell.strip() for cell in line.strip('|').split('|')]
            rows[cells[0]] = cells[3]
        for scope in {s for entry in catalog.values() for s in entry['scopes']}:
            needing = sum(scope in entry['scopes'] for entry in catalog.values())
            self.assertTrue(rows['`%s`' % scope].startswith(str(needing)), (scope, needing, rows['`%s`' % scope]))
        self.assertTrue(rows['`pipeline:read`'].startswith('8'))
        readme = (package.ROOT / 'README.md').read_text()
        self.assertIn('| `pipeline:read` | read | Run status, results, history, metrics and CI/CD metadata | 8 ', readme)

    def test_every_tool_has_explicit_consistent_hints(self):
        catalog = package.loadCatalog()
        self.assertGreaterEqual(len(catalog), 100)
        for name, entry in catalog.items():
            hints = entry['annotations']
            for hint in package.REQUIRED_HINTS:
                self.assertIsInstance(hints[hint], bool, (name, hint))
            if hints['readOnlyHint']:
                self.assertFalse(hints['destructiveHint'], name)
            self.assertTrue(entry['scopes'] and set(entry['scopes']) <= set(package.SCOPE_LABELS), name)
        broken = copy.deepcopy(catalog)
        broken['get_findings']['annotations']['destructiveHint'] = True
        with self.assertRaises(ValueError):
            package.validateCatalog(broken)
        del broken['get_findings']['annotations']['openWorldHint']
        with self.assertRaises(ValueError):
            package.validateCatalog(broken)

    def test_only_scan_starts_and_report_link_are_open_world_and_writes_are_documented(self):
        catalog = package.loadCatalog()
        # get_report_link mints a bearer URL anyone can open, so its effect leaves CLOY's records
        # (annotation correction, 1.2.1); every other tool stays closed-world.
        self.assertEqual({n for n, e in catalog.items() if e['annotations']['openWorldHint']},
                         {'run_security_scan', 'create_pipeline_run', 'get_report_link'})
        writes = {n for n, e in catalog.items() if not e['annotations']['readOnlyHint']}
        self.assertEqual(writes, set(package.WRITE_JUSTIFICATIONS))

    def test_every_hosted_tool_has_skill_guidance(self):
        referenced = set()
        for name in package.SKILLS:
            referenced |= set(package.TOOL_REFERENCE.findall((package.ROOT / 'skills' / name / 'SKILL.md').read_text()))
        self.assertEqual(referenced, set(package.KNOWN_TOOLS))

    def test_uncovered_tool_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = self.copyPlugin(directory)
            path = root / 'skills/security-posture/SKILL.md'
            path.write_text(path.read_text().replace('`get_ot_case`', 'the OT case tool'))
            with self.assertRaisesRegex(ValueError, 'get_ot_case'):
                package.validatePackage(root)

    def test_generated_tables_are_current_and_cover_every_tool(self):
        blocks = package.renderBlocks()
        for name in package.KNOWN_TOOLS:
            self.assertIn('| `%s` |' % name, blocks['annotations'])
        submission = (package.ROOT / 'SUBMISSION.md').read_text()
        self.assertEqual(package.applyBlocks(submission, blocks, ('annotations', 'scopes')), submission)
        with tempfile.TemporaryDirectory() as directory:
            root = self.copyPlugin(directory)
            (root / 'README.md').write_text((root / 'README.md').read_text().replace('| Purpose | Tools needing it |', '| Purpose | Count |', 1))
            with self.assertRaisesRegex(ValueError, 'out of date'):
                package.validatePackage(root)

    def test_submission_document_matches_manifest_and_has_no_secrets(self):
        manifest, _ = package.validatePackage()
        interface = manifest['extensions']['com.openai']['interface']
        submission = (package.ROOT / 'SUBMISSION.md').read_text()
        for field in ('displayName', 'shortDescription', 'developerName', 'category', *package.URL_FIELDS):
            self.assertIn(interface[field], submission, field)
        self.assertIn(manifest['version'], submission)
        self.assertNotRegex(submission, r'(?i)(password|secret|token)\s*[:=]\s*\S{8,}')
        self.assertNotIn('Bearer ey', submission)

    def test_archive_excludes_submitter_documents(self):
        with tempfile.TemporaryDirectory() as directory:
            archive = package.buildPackage(directory)
            with zipfile.ZipFile(archive) as bundle:
                self.assertFalse({'SUBMISSION.md', 'CHANGELOG.md'} & set(bundle.namelist()))
                self.assertFalse(any(n.startswith('scripts/') or n.startswith('tests/') for n in bundle.namelist()))

    def test_review_metadata_rules(self):
        base = json.loads((package.ROOT / 'plugin.json').read_text())
        cases = [
            lambda m: m['extensions']['com.openai']['review']['test_cases']['positive'].pop(),
            lambda m: m['extensions']['com.openai']['review']['test_cases']['negative'].pop(),
            lambda m: m['extensions']['com.openai']['review']['test_cases']['positive'][0].update(tools_triggered='made_up_tool'),
            lambda m: m['extensions']['com.openai']['review']['test_cases']['positive'][0].pop('expected_behavior'),
            lambda m: m['extensions']['com.openai']['review'].update(test_credentials='x'),
            lambda m: m['extensions']['com.openai']['review'].update(reviewer_instructions='x'),
            lambda m: m['extensions']['com.openai']['review'].update(demo_recording_url='http://example.org/v'),
            lambda m: m['extensions']['com.openai']['review'].pop('commerce_description'),
            lambda m: m['extensions']['com.openai']['publication'].update(release_notes=' '),
            lambda m: m['extensions']['com.openai']['publication'].update(countries=['us']),
            lambda m: m['extensions']['com.openai'].update(apps='./.app.json'),
            lambda m: m['extensions']['com.openai'].update(hooks='./hooks/hooks.json'),
            lambda m: m['extensions']['com.openai'].update(onboardingSkill='./skills/other/SKILL.md'),
            lambda m: m['extensions']['com.openai'].update(onboardingSkill='../outside/SKILL.md'),
        ]
        for index, mutate in enumerate(cases):
            with self.subTest(case=index), tempfile.TemporaryDirectory() as directory:
                root = self.copyPlugin(directory)
                manifest = copy.deepcopy(base)
                mutate(manifest)
                (root / 'plugin.json').write_text(json.dumps(manifest))
                with self.assertRaises(ValueError):
                    package.validatePackage(root)

    def test_interface_policy_rules(self):
        for changes in ({'displayName': 'CLOY Security MCP'}, {'defaultPrompt': ['Ask @CLOY Security for runs']},
                        {'brandColor': '#FFFFFF'}, {'brandColor': 'blue'}, {'brandColorDark': '#222222'},
                        {'shortDescription': 'Run\nscans'}):
            with self.subTest(changes=changes), tempfile.TemporaryDirectory() as directory:
                root = self.copyPlugin(directory)
                self.editInterface(root, **changes)
                with self.assertRaises(ValueError):
                    package.validatePackage(root)
        for field in ('logo', 'composerIcon'):
            with self.subTest(field=field), tempfile.TemporaryDirectory() as directory:
                root = self.copyPlugin(directory)
                manifest = json.loads((root / 'plugin.json').read_text())
                del manifest['extensions']['com.openai']['interface'][field]
                (root / 'plugin.json').write_text(json.dumps(manifest))
                with self.assertRaises(ValueError):
                    package.validatePackage(root)
        with tempfile.TemporaryDirectory() as directory:
            root = self.copyPlugin(directory)
            self.editInterface(root, brandColor='#10A37F', brandColorDark='#8CB4FF')
            package.validatePackage(root)

    def test_release_versions_must_agree(self):
        for filename, edit in (('package.json', lambda t: t.replace('"version": "', '"version": "9.', 1)),
                               ('CHANGELOG.md', lambda t: t.replace('## ', '## 0.0.1 - x\n\n## ', 1))):
            with self.subTest(filename=filename), tempfile.TemporaryDirectory() as directory:
                root = self.copyPlugin(directory)
                (root / filename).write_text(edit((root / filename).read_text()))
                with self.assertRaises(ValueError):
                    package.validatePackage(root)

    def test_skill_limits_and_commerce_guardrail(self):
        with tempfile.TemporaryDirectory() as directory:
            root = self.copyPlugin(directory)
            path = root / 'skills/security-cancel/SKILL.md'
            path.write_text('---\nname: security-cancel\ndescription: %s\n---\nbody\n' % ('x' * 1025))
            with self.assertRaises(ValueError):
                package.validatePackage(root)
            path.write_text('---\nname: security-cancel\ndescription: ok\n---\n\n')
            with self.assertRaises(ValueError):
                package.validatePackage(root)
        for name in ('security-run', 'security-account'):
            text = (package.ROOT / 'skills' / name / 'SKILL.md').read_text()
            self.assertRegex(text, r'(?i)never link to a (purchase|pricing)')
        for name in package.SKILLS:
            self.assertIn('Explicit user instructions take priority', (package.ROOT / 'skills' / name / 'SKILL.md').read_text())

    def test_write_tools_require_confirmation_in_skill(self):
        text = (package.ROOT / 'skills/security-changes/SKILL.md').read_text()
        for name, entry in package.loadCatalog().items():
            if not entry['annotations']['readOnlyHint'] and name not in ('run_security_scan', 'create_pipeline_run',
                                                                          'cancel_pipeline_run'):
                self.assertIn('`%s`' % name, text, name)
        self.assertIn("explicit confirmation", text)
        self.assertIn("confirm: true", text)

    def test_mcp_config_is_credential_free_streamable_http(self):
        raw = (package.ROOT / 'mcp.json').read_text()
        self.assertNotRegex(raw, r'(?i)authorization|bearer|secret|client_?id|extensions')
        self.assertEqual(json.loads(raw)['mcpServers']['cloy-security']['type'], 'streamable-http')


if __name__ == "__main__":
    unittest.main()
