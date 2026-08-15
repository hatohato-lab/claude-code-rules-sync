#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""claude-code-rules-sync インストーラ。

対象プロジェクト（既定: カレントディレクトリ）に対して、
  1. hook/rules_sync_check.py を <project>/.claude/hooks/ にコピー
  2. <project>/.claude/settings.json の UserPromptSubmit にフックを登録
を行う。既に登録済みなら何もしない。アンインストールは、コピーしたファイルを消し
settings.json から該当エントリを取り除くだけ。

使い方:
    python install.py [対象プロジェクトのパス]
"""

import json
import shutil
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HOOK_NAME = "rules_sync_check.py"


def main() -> int:
    src = Path(__file__).resolve().parent / "hook" / HOOK_NAME
    if not src.is_file():
        print("エラー: hook/rules_sync_check.py が見つかりません。リポジトリ直下で実行してください。")
        return 1

    proj = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path.cwd()
    hooks_dir = proj / ".claude" / "hooks"
    hooks_dir.mkdir(parents=True, exist_ok=True)
    dst = hooks_dir / HOOK_NAME
    shutil.copy2(src, dst)

    settings_path = proj / ".claude" / "settings.json"
    settings = {}
    if settings_path.is_file():
        try:
            settings = json.loads(settings_path.read_text(encoding="utf-8"))
        except Exception:
            print(f"エラー: {settings_path} がJSONとして読めません。手で直してから再実行してください。")
            return 1

    hooks = settings.setdefault("hooks", {})
    ups = hooks.setdefault("UserPromptSubmit", [])
    already = any(HOOK_NAME in json.dumps(entry) for entry in ups)
    if already:
        print("登録済みです（settings.json は変更していません）。")
    else:
        cmd = f'python -X utf8 "{dst.as_posix()}"'
        ups.append({"hooks": [{"type": "command", "command": cmd,
                               "timeout": 10, "statusMessage": "ルール更新を確認中"}]})
        settings_path.write_text(json.dumps(settings, ensure_ascii=False, indent=2) + "\n",
                                 encoding="utf-8")
        print(f"登録しました: {settings_path}")

    print(f"フック本体: {dst}")
    print("有効になるのは、このプロジェクトで次にチャットを開いた（または次に発言した）ときからです。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
