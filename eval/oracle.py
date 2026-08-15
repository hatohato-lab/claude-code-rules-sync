#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""claude-code-rules-sync の外部オラクル（機械判定eval）。

使い方:
    python eval/oracle.py --selftest

検査の柱は3つ:
  ①変更を正しく検知して通知する（追加・変更・削除）
  ②通知すべきでない場面で黙っている（新規セッション・変更なし・通知済み）
  ③壊れた状態でも本人の発言を止めない（常に exit 0）
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = Path(__file__).resolve().parent
HOOK = HERE.parent / "hook" / "rules_sync_check.py"

RESULTS = []


def check(name, ok, detail=""):
    RESULTS.append((name, ok))
    mark = "PASS" if ok else "FAIL"
    print(f"  [{mark}] {name}" + (f"  ({detail})" if detail and not ok else ""))


def run_hook(cwd: Path, session_id: str):
    """フックを本番同様に（stdinへJSON・cwd指定で）実行する。"""
    payload = json.dumps({"session_id": session_id, "cwd": str(cwd),
                          "hook_event_name": "UserPromptSubmit", "prompt": "test"})
    return subprocess.run([sys.executable, "-X", "utf8", str(HOOK)],
                          input=payload, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", cwd=str(cwd))


def bump_mtime(p: Path):
    """mtimeを確実に前進させる（同一秒内の書き換えを検知させるため）。"""
    st = p.stat()
    os.utime(p, (st.st_atime, st.st_mtime + 2))


def selftest() -> int:
    print("== claude-code-rules-sync oracle ==")
    tmp = Path(tempfile.mkdtemp(prefix="rules-sync-oracle-"))
    try:
        proj = tmp / "proj"
        rules = proj / ".claude" / "rules"
        rules.mkdir(parents=True)
        (rules / "01_あいさつ.md").write_text("# あいさつのルール\n", encoding="utf-8")
        (rules / "02_ほうこく.md").write_text("# 報告のルール\n", encoding="utf-8")

        # ① ルールフォルダが無いプロジェクトでは何もしない
        empty = tmp / "empty"
        empty.mkdir()
        r = run_hook(empty, "s1")
        check("ルール未使用のプロジェクトでは沈黙する（exit 0・出力なし）",
              r.returncode == 0 and not r.stdout.strip(), r.stderr[:200])

        # ② 新規セッションの初回は通知しない（開始時に最新を読んでいるため）
        r = run_hook(proj, "sessionA")
        check("新規セッションの初回は通知しない", r.returncode == 0 and not r.stdout.strip(),
              r.stdout[:200] or r.stderr[:200])
        state = proj / ".claude" / "hooks" / "_rules_sync_state.json"
        check("状態ファイルが作られる", state.is_file())

        # ③ 変更がなければ黙っている
        r = run_hook(proj, "sessionA")
        check("変更なしなら沈黙する", r.returncode == 0 and not r.stdout.strip())

        # ④ ルールを書き換えると通知する（ファイル名入り）
        f = rules / "01_あいさつ.md"
        f.write_text("# あいさつのルール（改訂）\n追記した。\n", encoding="utf-8")
        bump_mtime(f)
        r = run_hook(proj, "sessionA")
        check("変更を検知して通知する", r.returncode == 0 and "ルール更新" in r.stdout)
        check("通知に変更ファイル名が入る", "01_あいさつ.md" in r.stdout)
        check("通知に読み直しの指示が入る", "読み直" in r.stdout)

        # ⑤ 同じ変更を同じセッションに二度通知しない
        r = run_hook(proj, "sessionA")
        check("同じ変更は1回だけ通知する", r.returncode == 0 and not r.stdout.strip())

        # ⑥ 変更後に開いた新しいセッションには通知しない（開始時に読めている）
        r = run_hook(proj, "sessionB")
        check("変更後の新規セッションには通知しない", not r.stdout.strip())

        # ⑦ 追加と削除も種別つきで通知する
        (rules / "03_しんき.md").write_text("# 新しいルール\n", encoding="utf-8")
        os.replace(rules / "02_ほうこく.md", tmp / "退避_02.md")
        r = run_hook(proj, "sessionA")
        check("追加を検知する（追加: の表記）", "追加" in r.stdout and "03_しんき.md" in r.stdout)
        check("削除を検知する（削除: の表記）", "削除" in r.stdout and "02_ほうこく.md" in r.stdout)

        # ⑧ 状態ファイルが壊れていても落ちない
        state.write_text("{ これはJSONではない", encoding="utf-8")
        r = run_hook(proj, "sessionA")
        check("状態ファイルが壊れていても exit 0", r.returncode == 0)
        r = run_hook(proj, "sessionA")
        check("壊れた状態から自動復旧する（以後は沈黙）", r.returncode == 0 and not r.stdout.strip())

        # ⑨ stdinが空でも落ちない
        r2 = subprocess.run([sys.executable, "-X", "utf8", str(HOOK)], input="",
                            capture_output=True, text=True, encoding="utf-8",
                            errors="replace", cwd=str(proj))
        check("stdinが空でも exit 0", r2.returncode == 0)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    ok_all = all(ok for _, ok in RESULTS)
    n_ok = sum(1 for _, ok in RESULTS if ok)
    print(f"== 結果: {n_ok}/{len(RESULTS)} PASS ==")
    return 0 if ok_all else 1


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    print("使い方: python eval/oracle.py --selftest")
    sys.exit(2)
