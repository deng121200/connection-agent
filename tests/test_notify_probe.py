"""Diagnostic delivery policy with a fake desktop, never a real notification."""
import importlib.util
from pathlib import Path
import unittest
import uuid
import json
import tempfile
from concurrent.futures import ThreadPoolExecutor

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('notify_probe', ROOT / 'scripts/notify-probe.py')
probe = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(probe)


class DiagnosticTests(unittest.TestCase):
    def setUp(self):
        self.context = {'project': str(ROOT), 'thread_id': str(uuid.uuid4())}
        self.probe_id = str(uuid.uuid4())
        self.idle = {**self.context, 'turns': [{'status': 'completed'}]}
        self.calls = []
        self.saved = []

    def run_probe(self, **kwargs):
        defaults = dict(read=lambda: self.idle, send=self.send, sleeper=lambda _: None)
        defaults.update(kwargs)
        return probe.run_probe(self.context, self.probe_id,
                               lambda state: self.saved.append(dict(state)), **defaults)

    def send(self, *args):
        self.calls.append(args)
        return {'host_accepted': True}

    def test_waits_for_idle_and_sends_one_diagnostic(self):
        reads = iter([{**self.idle, 'turns': [{'status': 'inProgress'}]}, self.idle])
        result = self.run_probe(read=lambda: next(reads))
        self.assertEqual(result['status'], 'delivered')
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(result['send_attempts'], 1)
        self.assertFalse(result['model_called'])
        self.assertFalse(result['task_dispatched'])
        self.assertIn('未派发模型任务', probe.message(self.probe_id))
        self.assertNotIn('[Model Desk completion event]', probe.message(self.probe_id))

    def test_wrong_chat_or_project_never_sends(self):
        for current in ({**self.idle, 'thread_id': str(uuid.uuid4())},
                        {**self.idle, 'project': str(ROOT.parent)}):
            with self.subTest(current=current):
                self.assertEqual(self.run_probe(read=lambda: current)['status'], 'route_refused')
        self.assertEqual(self.calls, [])

    def test_unknown_delivery_does_not_retry(self):
        def unknown(*args):
            self.calls.append(args)
            raise TimeoutError()
        result = self.run_probe(send=unknown)
        self.assertEqual(result['status'], 'delivery_unknown')
        self.assertEqual(len(self.calls), 1)

    def test_rejected_delivery_does_not_retry(self):
        result = self.run_probe(send=lambda *args: {'host_accepted': False})
        self.assertEqual(result['status'], 'host_rejected')
        self.assertEqual(result['send_attempts'], 1)

    def test_expires_without_idle_or_prompt(self):
        times = iter([0, 181])
        result = self.run_probe(monotonic=lambda: next(times))
        self.assertEqual(result['status'], 'expired')
        self.assertEqual(self.calls, [])

    def test_concurrent_wire_claims_allow_exactly_one_send(self):
        temporary = ROOT / '.scratch/test-temp'
        temporary.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=temporary) as folder:
            folder = Path(folder)
            record = {**self.context, 'probe_id': self.probe_id,
                      'status': 'delivery_attempted', 'send_attempts': 1}
            (folder / (self.probe_id + '.json')).write_text(json.dumps(record), encoding='utf-8')

            def attempt(_):
                try:
                    probe.claim_send(folder, self.probe_id, self.context['thread_id'])
                    return True
                except FileExistsError:
                    return False

            with ThreadPoolExecutor(max_workers=2) as pool:
                self.assertEqual(sum(pool.map(attempt, range(2))), 1)

    def test_wire_claim_rejects_unbound_or_nonpending_record(self):
        temporary = ROOT / '.scratch/test-temp'
        temporary.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=temporary) as folder:
            folder = Path(folder)
            record = {**self.context, 'probe_id': self.probe_id,
                      'status': 'listening', 'send_attempts': 0}
            (folder / (self.probe_id + '.json')).write_text(json.dumps(record), encoding='utf-8')
            with self.assertRaises(ValueError):
                probe.claim_send(folder, self.probe_id, self.context['thread_id'])


if __name__ == '__main__':
    unittest.main()
