"""Bind upstream workflow templates only inside this project; never global rules."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
WORKER = ROOT / 'workbench/.local-worker'
sys.path.insert(0, str(WORKER))
import install_workflow_rules


def main():
    target = ROOT / '.codex'
    if target.is_symlink() or (target / install_workflow_rules.GUIDES_DIR_NAME).is_symlink():
        raise ValueError('项目规则目录不允许符号链接')
    paths = install_workflow_rules.sync_guides(target, ROOT / 'workbench')
    print(json.dumps({'scope': 'project', 'guides': str(install_workflow_rules.guides_dir(target)),
                      'files': len(paths), 'global_rules_changed': False}, ensure_ascii=False))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
