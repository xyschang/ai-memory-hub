"""備份或把已驗證的記憶還原到新檔。原檔永遠保留。"""
import argparse
from pathlib import Path
import sqlite3
import journal


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('backup','restore-copy'))
    parser.add_argument('destination',type=Path)
    parser.add_argument('--source',type=Path)
    args=parser.parse_args()
    if args.action=='restore-copy':
        if not args.source or not args.source.is_file():
            parser.error('請使用 --source 指定已備份的 SQLite 檔案。')
        journal.DB=args.source
    try:
        journal.backup(args.destination)
    except (OSError,sqlite3.Error,journal.MemoryUnavailable) as exc:
        parser.exit(1,f'未產生檔案：{exc}\\n')
    print(f'已完成並驗證：{args.destination.resolve()}')


if __name__=='__main__':
    main()
