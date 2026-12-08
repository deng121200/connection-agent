"""Versioned-layout regressions, with no native account or model access."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import shutil
import subprocess

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import workbuddy_executor as wb
import workbuddy_host_bridge as host
import workbuddy_worker as worker
import workbuddy_native_tools as native
import endpoint_readiness
from test_workbuddy_host_bridge import FakeControl, FakeData


class VersionedLayoutTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        for name in ('WorkBuddy-app.exe', 'resources/app.asar',
                     'resources/app.asar.unpacked/cli/bin/codebuddy',
                     'resources/app.asar.unpacked/cli/dist/codebuddy-lite-wb.mjs'):
            p = self.root / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(b'fixture')
        self.product = self.root / 'resources/app.asar.unpacked/cli/product.json'
        self.product.write_text(json.dumps({'productName': 'WorkBuddy'}), encoding='utf-8')
        self.package = {'name': '@genie/workbuddy-desktop', 'version': '5.12.3'}
        self.enterContext(patch.object(wb, '_asar_package', side_effect=lambda _: self.package))
        worker._installation.cache_clear()
        self.addCleanup(worker._installation.cache_clear)

    def test_version_owned_image_and_worker_share_layout(self):
        info = wb.installation(self.root)
        self.assertEqual(info['executable'], str(self.root / 'WorkBuddy-app.exe'))
        self.assertEqual(info, worker.installation({'home': str(self.root)}))

    def test_legacy_layout_stays_supported(self):
        (self.root / 'WorkBuddy.exe').write_bytes(b'legacy')
        for version in ('5.8.2', '5.8.3', '5.9.2', '5.9.3'):
            self.package['version'] = version
            self.assertEqual(wb.installation(self.root)['executable'], str(self.root / 'WorkBuddy.exe'))

    def test_launcher_does_not_replace_version_image(self):
        # A separate directory with only an updater launcher is incomplete.
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'WorkBuddy.exe').write_bytes(b'launcher')
            with self.assertRaises(ValueError):
                wb.installation(root)
        self.package['version'] = '5.9.3'
        with self.assertRaises(ValueError):
            wb.installation(self.root)

    def test_unknown_versions_and_wrong_product_are_rejected(self):
        for version in ('5.12.2', '5.12.4', '6.0.0'):
            self.package['version'] = version
            with self.assertRaises(ValueError):
                wb.installation(self.root)
        self.package['version'] = '5.12.3'
        self.product.write_text('{"productName":"Other"}', encoding='utf-8')
        with self.assertRaises(ValueError):
            wb.installation(self.root)

    def test_changed_image_invalidates_worker_cache_and_catalog_fingerprint(self):
        before = worker.installation({'home': str(self.root)})
        (self.root / 'WorkBuddy-app.exe').write_bytes(b'changed-image')
        after = worker.installation({'home': str(self.root)})
        self.assertNotEqual(before['fingerprint'], after['fingerprint'])

    def test_owned_native_session_checks_version_image_model_and_cleanup(self):
        info = wb.installation(self.root)
        class ConfirmedControl(FakeControl):
            def write(self, text):
                super().write(text)
                if json.loads(text)['method'] == 'session.kill':
                    response = json.loads(self.frames[-1])
                    response['result'] = {'ok': True, 'exitConfirmed': True}
                    self.frames[-1] = json.dumps(response) + '\n'
        control, data = ConfirmedControl(self.root), FakeData()
        data.api.WaitForSingleObject.return_value = 258
        images = []

        def factory(path, executable, expected_pid=None):
            images.append(executable)
            self.assertEqual(executable, info['executable'])
            if 'control-' in path:
                return control
            self.assertEqual(expected_pid, control.server_pid)
            return data

        client = host.create_client(info, self.root, self.root, 'deepseek-v4.1-flash',
                                   names=[host.profile_prefix(self.root) + 'control-a1234567'],
                                   pipe_factory=factory)
        self.addCleanup(client.close)
        response = client.connect()
        self.assertEqual(response['current_model_id'], 'deepseek-v4.1-flash')
        self.assertFalse(client.prompt_sent)
        self.assertEqual(control.requests[0]['params']['command'], info['executable'])
        self.assertEqual(control.requests[0]['params']['env']['CLIENT_INFO_PRODUCT_VERSION'], '5.12.3')
        data.api.WaitForSingleObject.return_value = 258
        client.process.terminate()
        kill = control.requests[-1]
        self.assertEqual(kill['method'], 'session.kill')
        self.assertEqual(kill['params']['expectedRuntimeId'], client.process.control.runtime_id)
        self.assertEqual(kill['params']['sessionId'], client.process.control.session_id)
        self.assertTrue(kill['params']['confirmExit'])
        data.api.WaitForSingleObject.return_value = 0
        client.close()
        self.assertEqual([r['method'] for r in control.requests], ['session.create', 'session.kill'])

    def test_foreign_profile_and_ambiguous_channels_refused(self):
        own = host.profile_prefix(self.root) + 'control-a1234567'
        for channels in (['workbuddy-foreign-sidecar-control-a1234567'], [own, own[:-1] + '8']):
            with self.assertRaises(host.HostUnavailable):
                host.create_client(wb.installation(self.root), self.root, self.root,
                                   'deepseek-v4.1-flash', names=channels,
                                   pipe_factory=lambda *args, **kwargs: self.fail('must not attach'))

    def test_confirmed_cleanup_refuses_missing_receipt_without_retry(self):
        control = host.LeaseControl(FakeControl(self.root), 'modeldesk-wb-' + '1' * 32,
                                    confirm_exit=True)
        control.runtime_id = '11111111-1111-4111-8111-111111111111'
        with self.assertRaises(wb.OutcomeUnknown):
            host.close_lease(control)
        self.assertEqual(len(control.pipe.requests), 1)
        with self.assertRaises(ValueError):
            host.close_lease(control)
        self.assertEqual(len(control.pipe.requests), 1)

    @unittest.skipUnless(shutil.which('node'), 'Node required for actual native hook check')
    def test_5123_glob_hook_returns_content_array_and_filters_private_paths(self):
        run = self.root / '.model-desk/runs/glob-5123'
        job = native.prepare(run, self.root, 'glob-5123', ['a.py'], [], 'edit', native_version='5.12.3')
        self.assertEqual(native.load(job)['glob_output_contract'], 'content-v1')
        event = {'hook_event_name': 'SessionStart', 'session_id': 'owned-5123',
                 'cwd': str(self.root), 'tool_input': {}}

        def hook(value):
            result = subprocess.run([shutil.which('node'), str(native.GUARD), str(job)],
                                    input=json.dumps(value), text=True, encoding='utf-8', capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            return json.loads(result.stdout)

        hook(event)
        response = hook({**event, 'hook_event_name': 'PostToolUse', 'tool_name': 'Glob',
                         'tool_response': [str(self.root / 'a.py'), str(job),
                                           str(self.root / '.env')]})
        self.assertEqual(response['hookSpecificOutput']['updatedToolOutput'], [str(self.root / 'a.py')])

    def test_natural_exit_is_unknown_and_does_not_claim_host_cleanup(self):
        control = host.LeaseControl(FakeControl(self.root), 'modeldesk-wb-' + '2' * 32,
                                    confirm_exit=True)
        control.runtime_id = '11111111-1111-4111-8111-111111111111'
        data = FakeData()
        data.api.WaitForSingleObject.return_value = 0
        process = host.OwnedHostProcess(control, data, 1, {'pid': 200})
        with self.assertRaisesRegex(wb.OutcomeUnknown, 'cleanup unknown'):
            process.terminate()
        self.assertEqual(control.pipe.requests, [])
        process.release()

    def test_missing_new_transport_has_actionable_readonly_diagnostic(self):
        config = {'home': str(self.root), 'profile': str(self.root)}
        with patch.object(worker, 'configuration', return_value=config), \
                patch.object(worker.os, 'listdir', return_value=[]):
            result = worker.availability()
        self.assertTrue(result['installed'])
        self.assertFalse(result['ready'])
        self.assertEqual(result['readiness']['code'], 'native_transport_unavailable')
        self.assertIn('Agent Harness', result['message'])
        self.assertIn('重复发送预热消息', result['readiness']['next_step'])
        self.assertFalse((self.root / worker.CATALOG).exists())
        # Both brain hosts use the shared endpoint explanation.
        row = {'id': 'workbuddy', 'readable': True, 'enabled': True, 'models': [],
               'current_model': None, 'runtime': result}
        diagnostic = endpoint_readiness.diagnose(row, {'enabled': True, 'model_scope': 'all'})
        self.assertIn('native_transport_unavailable', [item['code'] for item in diagnostic['issues']])

    def test_missing_legacy_channel_retains_original_reason(self):
        with self.assertRaises(host.HostUnavailable):
            host.channel_for({'version': '5.9.3'}, self.root, [])
        with self.assertRaises(endpoint_readiness.DiagnosticError) as error:
            host.channel_for({'version': '5.12.3'}, self.root, [])
        self.assertEqual(error.exception.code, 'native_transport_unavailable')


if __name__ == '__main__':
    unittest.main()
