"""Dots 的无病情定时入口。无提醒时不产生标准输出。"""
import argparse
import os
import sqlite3
import sys

from cryptography.exceptions import InvalidTag

from vita import execute


def main():
    """按宿主环境检查问询时机，仅显式领取时输出通用通知，故障以退出码 2 表示。"""
    parser = argparse.ArgumentParser(description="生息定时问询，默认只预演")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--claim", action="store_true", help="领取本日名额，交给已授权的私人渠道")
    mode.add_argument("--dry-run", action="store_true", help="仅返回是否到期")
    args = parser.parse_args()
    try:
        result = execute(dict(op="tick", profile=os.environ["VITATRACE_PROFILE"], dry_run=not args.claim))
    except (KeyError, ValueError, OSError, sqlite3.Error, InvalidTag):
        return 2
    if result["deliver"]:
        sys.stdout.buffer.write(result["notification"].encode("utf-8") + b"\n")
    elif not args.claim:
        print("due" if result["due"] else "quiet")
    return 0


if __name__ == "__main__":
    sys.exit(main())
