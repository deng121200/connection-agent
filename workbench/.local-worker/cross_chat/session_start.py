"""SessionStart 钩子脚本：向新聊天注入协作方法简报（只读，不写文件）。"""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cross_chat.briefing import briefing


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stdout.write(briefing())


if __name__ == '__main__':
    main()
