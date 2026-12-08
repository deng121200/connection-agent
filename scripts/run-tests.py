"""Run unchanged offline suites with deterministic task-local temporary paths."""
from pathlib import Path
import os
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


def main():
    # Desktop shells inject process-local Git options. Some mock subprocess
    # environments drop empty values while keeping their count, breaking Git.
    # Do not propagate this host-only injection into isolated fixture repos.
    for key in list(os.environ):
        if key == 'GIT_CONFIG_COUNT' or key.startswith(('GIT_CONFIG_KEY_', 'GIT_CONFIG_VALUE_')):
            os.environ.pop(key)
    temporary = ROOT / '.scratch/test-temp'
    temporary.mkdir(parents=True, exist_ok=True)
    # Avoid Windows' short TEMP alias: fixtures and Node guards compare paths.
    tempfile.tempdir = str(temporary)
    suite = unittest.defaultTestLoader.discover(
        str(ROOT / 'workbench/.local-worker/tests'), pattern=sys.argv[1])
    return 0 if unittest.TextTestRunner(verbosity=1).run(suite).wasSuccessful() else 1


if __name__ == '__main__':
    raise SystemExit(main())
