#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""claude-code-rules-sync — ルールの変更を、開いている全チャットに知らせるフック。

背景:
  Claude Code のルール（.claude/rules/ 配下）は、チャット開始時に一度だけ読み込まれる。
  会話の途中でルールを追加・変更しても、開いているチャットには届かない。
  ルールはトライ&エラーで頻繁に変わるため、変更のたびにチャットを作り直すのは現実的でない。

仕組み:
  UserPromptSubmit フックとして毎回の発言時に走り、.claude/rules/ の状態
  （ファイル名・更新時刻・サイズ）を前回の記録と比べる。変わっていれば
  「どのルールが変わったか＋読み直しの指示」を文脈に挟む。

設計上の決まり:
  - セッションごとに記録を持つ（新しいチャットは開始時にルールを読むため、初回は黙って記録だけ）
  - 通知は同じ変更につき1セッション1回だけ
  - どんな異常でも exit 0（本人の発言を止めない）。通信なし・標準ライブラリのみ
"""

import json
import os
import sys
import time
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

MAX_SESSIONS = 30   # 記録を残すセッション数（古いものから捨てる）
MAX_LIST = 10       # 通知に並べるファイル名の上限（種別ごと）


def snapshot(rules_dir: Path) -> dict:
    """ルールフォルダの現状を {相対パス: "mtime:size"} で返す。"""
    snap = {}
    for p in sorted(rules_dir.rglob("*.md")):
        try:
            st = p.stat()
            rel = p.relative_to(rules_dir).as_posix()
            snap[rel] = f"{int(st.st_mtime)}:{st.st_size}"
        except OSError:
            continue
    return snap


def diff(old: dict, new: dict):
    added = sorted(k for k in new if k not in old)
    removed = sorted(k for k in old if k not in new)
    changed = sorted(k for k in new if k in old and new[k] != old[k])
    return added, changed, removed


def clip(names):
    shown = names[:MAX_LIST]
    extra = len(names) - len(shown)
    s = "、".join(shown)
    return s + (f" ほか{extra}件" if extra > 0 else "")


def main() -> int:
    try:
        raw = sys.stdin.read()
        data = json.loads(raw) if raw.strip() else {}
    except Exception:
        data = {}
    if not isinstance(data, dict):
        data = {}

    cwd = Path(data.get("cwd") or os.getcwd())
    sid = str(data.get("session_id") or "default")

    rules_dir = cwd / ".claude" / "rules"
    if not rules_dir.is_dir():
        return 0  # ルールを使っていないプロジェクトでは何もしない

    state_file = cwd / ".claude" / "hooks" / "_rules_sync_state.json"
    try:
        state = json.loads(state_file.read_text(encoding="utf-8"))
        assert isinstance(state, dict)
    except Exception:
        state = {}
    sessions = state.get("sessions")
    if not isinstance(sessions, dict):
        sessions = {}

    now = snapshot(rules_dir)
    rec = sessions.get(sid)

    if isinstance(rec, dict) and isinstance(rec.get("files"), dict):
        added, changed, removed = diff(rec["files"], now)
        if added or changed or removed:
            parts = []
            if added:
                parts.append(f"追加: {clip(added)}")
            if changed:
                parts.append(f"変更: {clip(changed)}")
            if removed:
                parts.append(f"削除: {clip(removed)}")
            print("【ルール更新】.claude/rules が変更されました（" + " ／ ".join(parts) + "）。")
            print("このチャットが開始時に読んだルールは古い可能性があります。"
                  "追加・変更されたファイルを読み直してから、本題に答えてください。")
    # 初見のセッションは通知しない（開始時に最新ルールを読んでいるため）。記録だけ残す。

    sessions[sid] = {"files": now, "ts": time.time()}
    if len(sessions) > MAX_SESSIONS:
        for old_sid in sorted(sessions, key=lambda s: sessions[s].get("ts", 0))[:-MAX_SESSIONS]:
            del sessions[old_sid]

    try:
        state_file.parent.mkdir(parents=True, exist_ok=True)
        state_file.write_text(json.dumps({"sessions": sessions}, ensure_ascii=False),
                              encoding="utf-8")
    except OSError:
        pass
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        sys.exit(0)  # フックの事故で本人の発言を止めない
