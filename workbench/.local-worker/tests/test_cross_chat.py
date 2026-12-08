"""跨聊天脚本离线测试：状态目录、简报、意图检测、派发准备、验收与通知。"""
from pathlib import Path
import json
import os
import shutil
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

_TEMP = tempfile.mkdtemp(prefix='cross-chat-tests-', dir=os.environ.get('TEMP'))
os.environ['CONNECTION_AGENT_STATE_ROOT'] = str(Path(_TEMP) / 'chats')

from cross_chat import accept as accept_mod
from cross_chat import briefing as briefing_mod
from cross_chat import chat_state
from cross_chat import dispatch_ui
from cross_chat import install_hooks
from cross_chat import notify_chat
from cross_chat import prompt_submit

THREAD = '11111111-2222-3333-4444-555555555555'


class CrossChatStateTests(unittest.TestCase):
    def test_state_root_override(self):
        self.assertEqual(str(chat_state.state_root()), str(Path(_TEMP) / 'chats'))

    def test_thread_id_validation(self):
        self.assertEqual(chat_state.validate_thread_id(THREAD), THREAD)
        with self.assertRaises(ValueError):
            chat_state.validate_thread_id('not-a-uuid')
        with self.assertRaises(ValueError):
            chat_state.validate_thread_id('')

    def test_task_roundtrip_stays_in_temp_root(self):
        data = {'thread_id': THREAD, 'task_text': 'hello'}
        path = chat_state.write_record(THREAD, 'task.json', data)
        self.assertTrue(str(path).startswith(str(Path(_TEMP))))
        self.assertFalse(str(path).startswith(str(chat_state.ROOT)))
        self.assertEqual(chat_state.read_record(THREAD, 'task.json'), data)

    def test_missing_record_is_none(self):
        self.assertIsNone(chat_state.read_record(THREAD, 'missing.json'))


class BriefingTests(unittest.TestCase):
    def test_briefing_content_and_size(self):
        text = briefing_mod.briefing()
        self.assertLessEqual(len(text), briefing_mod.MAX_BRIEFING_CHARS)
        for keyword in ('DeepSeek-V4.1-Flash', 'workflow_settings', 'notify-probe', '粘贴'):
            self.assertIn(keyword, text)


class PromptSubmitTests(unittest.TestCase):
    def test_work_request_detection(self):
        for prompt in ('帮我把这个任务派给 WorkBuddy 执行', '请工作台写个脚本', 'WorkBuddy 来做这件事'):
            self.assertTrue(prompt_submit.is_work_request(prompt))
        for prompt in ('今天天气怎么样', '帮我解释这段代码'):
            self.assertFalse(prompt_submit.is_work_request(prompt))

    def test_run_injects_template_only_for_work_requests(self):
        self.assertIn('DeepSeek-V4.1-Flash', prompt_submit.run(json.dumps({'prompt': '派任务给 WorkBuddy'})))
        self.assertEqual('', prompt_submit.run(json.dumps({'prompt': '你好'})))
        self.assertEqual('', prompt_submit.run(''))
        self.assertEqual('', prompt_submit.run('not json'))


class DispatchTests(unittest.TestCase):
    def test_prepare_and_guide(self):
        path = dispatch_ui.prepare(THREAD, '写一个函数')
        self.assertTrue(path.exists())
        record = json.loads(path.read_text(encoding='utf-8'))
        self.assertEqual(record['task_text'], '写一个函数')
        self.assertEqual(record['required_model_label'], 'DeepSeek-V4.1-Flash')
        text = dispatch_ui.guide(THREAD)
        self.assertIn('DeepSeek-V4.1-Flash', text)
        self.assertIn('Ctrl+A', text)
        self.assertIn('artifacts', text)

    def test_empty_task_rejected(self):
        with self.assertRaises(ValueError):
            dispatch_ui.prepare(THREAD, '   ')

    def test_workbuddy_running_detection(self):
        def fake(cmd, **kwargs):
            return SimpleNamespace(returncode=0, stdout='\r\n"WorkBuddy-app.exe","123","Console","1","80,000 K"\r\n', stderr='')

        self.assertTrue(dispatch_ui.workbuddy_running(runner=fake))
        self.assertFalse(dispatch_ui.workbuddy_running(runner=lambda cmd, **kwargs: SimpleNamespace(returncode=0, stdout='INFO: No tasks', stderr='')))


class AcceptTests(unittest.TestCase):
    def setUp(self):
        self.artifact_dir = Path(_TEMP) / 'artifacts'
        shutil.rmtree(self.artifact_dir, ignore_errors=True)
        self.artifact_dir.mkdir(parents=True, exist_ok=True)
        (self.artifact_dir / 'test_ok_math.py').write_text(
            'import unittest\n\nclass T(unittest.TestCase):\n    def test_one(self):\n        self.assertEqual(1, 1)\n',
            encoding='utf-8')

    def test_rerun_and_accept_ok(self):
        rerun = accept_mod.rerun_tests(self.artifact_dir)
        self.assertEqual(rerun['exit_code'], 0)
        self.assertIn('OK', rerun['output_tail'])
        path = accept_mod.accept(THREAD, self.artifact_dir)
        record = json.loads(path.read_text(encoding='utf-8'))
        self.assertTrue(record['accepted'])
        self.assertEqual(record['unknown'], ['积分消耗', '底层请求次数'])

    def test_failing_tests_not_accepted(self):
        (self.artifact_dir / 'test_bad.py').write_text(
            'import unittest\n\nclass T(unittest.TestCase):\n    def test_bad(self):\n        self.assertEqual(1, 2)\n',
            encoding='utf-8')
        rerun = accept_mod.rerun_tests(self.artifact_dir)
        self.assertNotEqual(rerun['exit_code'], 0)

    def test_inspect_native(self):
        jsonl = Path(_TEMP) / 'session.jsonl'
        jsonl.write_text('\n'.join([
            json.dumps({'type': 'message', 'sessionId': 's-1', 'providerData': {'conversationRequestId': 'r-1'}}),
            json.dumps({'type': 'reasoning', 'model': 'deepseek-v4.1-flash'}),
            json.dumps({'type': 'acp-terminal-state', 'providerData': {'stopReason': 'end_turn', 'finishReason': 'stop'}}),
            'not-json-line',
        ]), encoding='utf-8')
        native = accept_mod.inspect_native(jsonl)
        self.assertEqual(native['models_seen'], ['deepseek-v4.1-flash'])
        self.assertEqual(native['session_ids'], ['s-1'])
        self.assertEqual(native['terminal_state'], {'stopReason': 'end_turn', 'finishReason': 'stop'})

    def test_notification_ready_requires_task_artifacts_tests_and_native_evidence(self):
        thread = str(uuid.uuid4())
        dispatch_ui.prepare(thread, '当前任务')
        task = chat_state.read_record(thread, 'task.json')
        task['artifacts_dir'] = str(self.artifact_dir)
        chat_state.write_record(thread, 'task.json', task)
        native = {'models_seen': ['deepseek-v4.1-flash'], 'session_ids': ['session-1'],
                  'request_ids': ['request-1'], 'tools_seen': ['Write'],
                  'terminal_state': {'stopReason': 'end_turn', 'finishReason': 'stop'}}
        with patch.object(accept_mod, 'inspect_native', return_value=native):
            record = json.loads(accept_mod.accept(thread, self.artifact_dir, 'mock.jsonl').read_text(encoding='utf-8'))
            self.assertTrue(record['notification_ready'])
        for change in ({'models_seen': ['other']}, {'session_ids': []}, {'request_ids': []},
                       {'tools_seen': []}, {'terminal_state': None}):
            with self.subTest(change=change), patch.object(accept_mod, 'inspect_native', return_value={**native, **change}):
                record = json.loads(accept_mod.accept(thread, self.artifact_dir, 'mock.jsonl').read_text(encoding='utf-8'))
                self.assertFalse(record['notification_ready'])
        record = json.loads(accept_mod.accept(thread, self.artifact_dir).read_text(encoding='utf-8'))
        self.assertFalse(record['notification_ready'])
        with patch.object(accept_mod, 'inspect_native', return_value=native), patch.object(
                accept_mod, 'rerun_tests', return_value={'exit_code': 0, 'output_tail': 'Ran 0 tests\nOK'}):
            record = json.loads(accept_mod.accept(thread, self.artifact_dir, 'mock.jsonl').read_text(encoding='utf-8'))
            self.assertFalse(record['notification_ready'])
        task['artifacts_dir'] = str(Path(_TEMP) / 'other-artifacts')
        chat_state.write_record(thread, 'task.json', task)
        with patch.object(accept_mod, 'inspect_native', return_value=native):
            record = json.loads(accept_mod.accept(thread, self.artifact_dir, 'mock.jsonl').read_text(encoding='utf-8'))
            self.assertFalse(record['notification_ready'])


class NotifyTests(unittest.TestCase):
    def setUp(self):
        self.thread = str(uuid.uuid4())
        self.probe_id = str(uuid.uuid4())
        self.identity = patch.object(notify_chat.desktop, 'calling_thread', return_value=self.thread)
        self.identity.start()
        self.addCleanup(self.identity.stop)
        self.receipt = {'probe_id': self.probe_id, 'thread_id': self.thread,
                        'project': str(chat_state.ROOT), 'status': 'delivered',
                        'send_attempts': 1, 'model_called': False, 'task_dispatched': False}
        self.sent = []
        dispatch_ui.prepare(self.thread, '离线测试任务')

    def start(self):
        return notify_chat.start(self.thread, probe_start=lambda: {
            **self.receipt, 'status': 'listening', 'send_attempts': 0})

    def send(self, *args):
        self.sent.append(args)
        return {'host_accepted': True}

    def prepare_accepted(self):
        task = chat_state.read_record(self.thread, 'task.json')
        task_id = task['task_id']
        chat_state.write_record(self.thread, 'accept.json', {
            'thread_id': self.thread, 'task_id': task_id, 'accepted': True,
            'notification_ready': True, 'artifact_dir': task['artifacts_dir']})
        return task_id

    def notify(self, task_id='task-1'):
        return notify_chat.notify(self.thread, [task_id], self.probe_id,
                                  receipt_reader=lambda _: self.receipt, sender=self.send)

    def test_start_records_probe_and_refuses_duplicate(self):
        state = self.start()
        self.assertEqual(state['status'], 'waiting_probe')
        self.assertEqual(chat_state.read_record(self.thread, 'notify.json'), state)
        with self.assertRaises(FileExistsError):
            self.start()

    def test_second_task_has_separate_claim_and_keeps_old_state(self):
        task_id = self.prepare_accepted()
        self.start()
        self.notify(task_id)
        dispatch_ui.prepare(self.thread, '第二个任务')
        self.assertEqual(self.start()['status'], 'waiting_probe')
        self.assertEqual(chat_state.read_record(self.thread, 'notify-{}.json'.format(task_id))['status'], 'delivered')

    def test_delivered_probe_allows_one_completion_notification(self):
        task_id = self.prepare_accepted()
        self.start()
        self.assertEqual(self.notify(task_id)['status'], 'delivered')
        self.assertEqual(len(self.sent), 1)
        self.assertTrue(self.sent[0][1].startswith('[Model Desk completion event] '))
        self.assertIn(task_id, self.sent[0][1])
        with self.assertRaises(ValueError):
            self.notify(task_id)
        self.assertEqual(len(self.sent), 1)

    def test_receipt_failure_or_mismatch_blocks_send(self):
        for change in ({'status': 'expired'}, {'status': 'delivery_unknown'},
                       {'status': 'host_rejected'}, {'send_attempts': 2},
                       {'model_called': True}, {'task_dispatched': True},
                       {'thread_id': THREAD}, {'probe_id': THREAD}, {'project': 'C:/other'}):
            with self.subTest(change=change):
                chat_state.write_record(self.thread, 'notify.json', {
                    'thread_id': self.thread, 'probe_id': self.probe_id,
                    'task_id': chat_state.read_record(self.thread, 'task.json')['task_id'],
                    'status': 'waiting_probe', 'send_attempts': 0})
                with patch.dict(self.receipt, change):
                    self.assertTrue(self.notify()['status'].startswith('blocked_'))
                self.assertEqual(self.sent, [])

    def test_active_probe_does_not_wait_or_send(self):
        self.start()
        self.receipt['status'] = 'listening'
        self.assertEqual(self.notify()['status'], 'waiting_probe')
        self.assertEqual(self.sent, [])

    def test_notification_requires_matching_acceptance(self):
        self.start()
        with self.assertRaises(ValueError):
            self.notify()
        self.assertEqual(self.sent, [])

    def test_wrong_artifact_or_incomplete_evidence_blocks_notification(self):
        task_id = self.prepare_accepted()
        for change in ({'artifact_dir': 'C:/unrelated'}, {'notification_ready': False}, {'thread_id': THREAD}):
            with self.subTest(change=change):
                self.start() if not chat_state.read_record(self.thread, 'notify.json') else None
                state = chat_state.read_record(self.thread, 'notify.json')
                state['status'] = 'waiting_probe'
                chat_state.write_record(self.thread, 'notify.json', state)
                accepted = chat_state.read_record(self.thread, 'accept.json')
                accepted.update(change)
                chat_state.write_record(self.thread, 'accept.json', accepted)
                with self.assertRaises(ValueError):
                    self.notify(task_id)
                self.assertEqual(self.sent, [])

    def test_unknown_delivery_is_persisted_and_never_retried(self):
        task_id = self.prepare_accepted()
        self.start()
        with self.assertRaises(RuntimeError):
            notify_chat.notify(self.thread, [task_id], self.probe_id,
                               receipt_reader=lambda _: self.receipt,
                               sender=lambda *args: (_ for _ in ()).throw(RuntimeError('unknown')))
        self.assertEqual(chat_state.read_record(self.thread, 'notify.json')['status'], 'delivery_unknown')
        with self.assertRaises(ValueError):
            self.notify(task_id)

    def test_wrong_calling_chat_rejected(self):
        with self.assertRaises(ValueError):
            notify_chat.start(THREAD)
        with self.assertRaises(ValueError):
            notify_chat.notify(THREAD, ['task-1'], self.probe_id)

    def test_read_probe_receipt(self):
        root = Path(_TEMP) / 'probe-root'
        folder = root / '.scratch' / 'notify-probes'
        folder.mkdir(parents=True, exist_ok=True)
        (folder / (self.probe_id + '.json')).write_text(json.dumps(self.receipt), encoding='utf-8')
        self.assertEqual(notify_chat.read_probe_receipt(self.probe_id, root=root), self.receipt)
        with self.assertRaises(ValueError):
            notify_chat.read_probe_receipt('../bad', root=root)

    def test_cli_requires_notify_arguments(self):
        with patch('sys.stderr'), self.assertRaises(SystemExit) as error:
            notify_chat.main(['--notify', '--thread', self.thread])
        self.assertEqual(error.exception.code, 2)

    def test_start_probe_mocked(self):
        calls = []

        def fake(cmd, **kwargs):
            calls.append(cmd)
            return SimpleNamespace(returncode=0, stdout=json.dumps({'status': 'listening', 'probe_id': 'p-1', 'send_attempts': 0}), stderr='')

        data = notify_chat.start_probe(runner=fake)
        self.assertEqual(data['probe_id'], 'p-1')
        self.assertTrue(any('notify-probe.py' in str(arg) for arg in calls[0]))
        self.assertIn('--start', calls[0])

    def test_start_probe_failure_raises(self):
        def fake(cmd, **kwargs):
            return SimpleNamespace(returncode=1, stdout='', stderr='boom')

        with self.assertRaises(RuntimeError):
            notify_chat.start_probe(runner=fake)


class InstallHooksTests(unittest.TestCase):
    def test_hooks_json_references_both_scripts(self):
        payload = install_hooks.hooks_json(sys.executable)
        self.assertEqual(payload['hooks']['SessionStart'][0]['matcher'], 'startup|resume')
        session_cmd = payload['hooks']['SessionStart'][0]['hooks'][0]['commandWindows']
        self.assertIn('session_start.py', session_cmd)
        self.assertIn('prompt_submit.py', payload['hooks']['UserPromptSubmit'][0]['hooks'][0]['commandWindows'])
        self.assertEqual(payload['hooks']['SessionStart'][0]['hooks'][0]['additionalContextLimit'], 3000)

    def test_install_dry_run_does_not_write(self):
        target = Path(_TEMP) / 'codex-dry'
        result = install_hooks.install(target, sys.executable)
        self.assertEqual(result['reason'], 'dry_run')
        self.assertFalse((target / 'hooks.json').exists())

    def test_install_creates_then_reports_unchanged(self):
        target = Path(_TEMP) / 'codex-real'
        first = install_hooks.install(target, sys.executable, apply=True)
        self.assertTrue(first['installed'])
        second = install_hooks.install(target, sys.executable)
        self.assertEqual(second['reason'], 'unchanged')

    def test_install_backs_up_different_existing_file(self):
        target = Path(_TEMP) / 'codex-backup'
        target.mkdir(parents=True, exist_ok=True)
        (target / 'hooks.json').write_text('{"old": true}', encoding='utf-8')
        result = install_hooks.install(target, sys.executable, apply=True)
        self.assertTrue(result['installed'])
        self.assertIsNotNone(result['backup'])
        self.assertTrue(Path(result['backup']).exists())

    def test_install_rejects_reparse_points_in_ancestors(self):
        target = Path(_TEMP) / 'junction' / 'codex'
        with patch.object(install_hooks, '_is_reparse', side_effect=lambda p: p.name == 'junction'):
            with self.assertRaises(ValueError):
                install_hooks.install(target, sys.executable, apply=True)
        self.assertFalse(target.exists())

    def test_install_rejects_linked_hooks_file(self):
        target = Path(_TEMP) / 'linked-file'
        with patch.object(install_hooks, '_is_reparse', side_effect=lambda p: p.name == 'hooks.json'):
            with self.assertRaises(ValueError):
                install_hooks.install(target, sys.executable, apply=True)
        self.assertFalse(target.exists())


def tearDownModule():
    shutil.rmtree(_TEMP, ignore_errors=True)


if __name__ == '__main__':
    unittest.main()
