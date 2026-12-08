"""跨聊天脚本离线测试：状态目录、简报、意图检测、派发准备、验收与通知。"""
from pathlib import Path
import json
import os
import shutil
import sys
import tempfile
from types import SimpleNamespace
import unittest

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


class NotifyTests(unittest.TestCase):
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
        result = install_hooks.install(target, sys.executable, dry_run=True)
        self.assertEqual(result['reason'], 'dry_run')
        self.assertFalse((target / 'hooks.json').exists())

    def test_install_creates_then_reports_unchanged(self):
        target = Path(_TEMP) / 'codex-real'
        first = install_hooks.install(target, sys.executable)
        self.assertTrue(first['installed'])
        second = install_hooks.install(target, sys.executable)
        self.assertEqual(second['reason'], 'unchanged')

    def test_install_backs_up_different_existing_file(self):
        target = Path(_TEMP) / 'codex-backup'
        target.mkdir(parents=True, exist_ok=True)
        (target / 'hooks.json').write_text('{"old": true}', encoding='utf-8')
        result = install_hooks.install(target, sys.executable)
        self.assertTrue(result['installed'])
        self.assertIsNotNone(result['backup'])
        self.assertTrue(Path(result['backup']).exists())


def tearDownModule():
    shutil.rmtree(_TEMP, ignore_errors=True)


if __name__ == '__main__':
    unittest.main()
