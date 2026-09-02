# claude-code-rules-sync

**ルールを書き換えたら、開いている全チャットに「読み直して」が自動で届く。**

*A Claude Code hook that notifies every open chat when your rules change — because rules are only loaded once, at session start.*

## しくみ（図解）

![しくみ](docs/しくみ.svg)

## 解決する問題

Claude Code のルール（`.claude/rules/` 配下）は、**チャット開始時に一度だけ**読み込まれます。
会話の途中でルールを追加・変更しても、開いているチャットには届きません。

ルールはトライ&エラーで頻繁に変わります。そのたびに全チャットを作り直すのは現実的ではなく、
かといって放置すると「直したはずのルールが守られない」が起き続けます。

このフックは、その隙間を埋めます。

## 仕組み

```mermaid
%%{init: {'theme':'neutral'}}%%
flowchart TD
  A["ルールを書き換える<br>（どのチャットからでも・手editでも）"] --> B[".claude/rules/ の<br>ファイル名・更新時刻・サイズが変わる"]
  B --> C{"各チャットの次の発言時<br>フックが前回の記録と比較"}
  C -->|"差分あり"| D["【ルール更新】追加/変更/削除の<br>ファイル名＋読み直し指示を文脈に挿入"]
  C -->|"差分なし"| E["何もしない（沈黙）"]
  D --> F["そのチャットのClaudeが<br>変わったルールを読み直してから本題に答える"]
```

- **セッションごとに記録**を持ちます。新しいチャットは開始時に最新ルールを読んでいるので、初回は黙って記録だけ取ります
- 通知は**同じ変更につき1セッション1回**だけ。うるさくなりません
- どんな異常でも exit 0（あなたの発言を止めません）。完全ローカル・通信なし・標準ライブラリのみ

## 導入（1回だけ）

```bash
git clone https://github.com/hatohato-lab/claude-code-rules-sync
cd claude-code-rules-sync
python install.py <対象プロジェクトのパス>
```

Python 3.8+ のみ。`<project>/.claude/hooks/` へのコピーと、`settings.json` への登録を行います。

## 通知の実例

ルールを1本書き換えた後、開いていたチャットに何か話しかけると、返答の前にこう挟まります。

```
【ルール更新】.claude/rules が変更されました（変更: 07_チャットの書式.md）。
このチャットが開始時に読んだルールは古い可能性があります。
追加・変更されたファイルを読み直してから、本題に答えてください。
```

## eval（機械判定14項目）

```bash
python eval/oracle.py --selftest
```

14項目。検知の正しさ（追加・変更・削除）、沈黙すべき場面で黙ること
（新規セッション・変更なし・通知済み）、壊れた状態ファイルからの自動復旧を自動判定します。

## 制限・注意

- 通知が届くのは**そのチャットに次の発言があったとき**です。放置中のチャットには届きません（届く必要もありません）
- 通知は「読み直しの指示」であり、セッション開始時の読み込みと同格ではありません。確実さが要る場面では新しいチャットを開いてください
- 変更検知は ファイル名・更新時刻・サイズ によります。内容が同じでも touch すれば通知されます
- 対象は `.claude/rules/` 配下の `*.md` です（サブフォルダ含む）


## 関連ツール（Claude Code 運用ファミリー）

同じ思想（機械判定の eval 同梱・フェイルオープン・判断は人間に返す）で作った道具の家族です。

| ツール | 役割 |
|---|---|
| [claude-code-hikitsugi](https://github.com/hatohato-lab/claude-code-hikitsugi) | チャット乗り換え時の引き継ぎ（過去→未来） |
| **claude-code-rules-sync**（本リポジトリ） | ルール変更の全チャット通知（放送） |
| [claude-code-kokuban](https://github.com/hatohato-lab/claude-code-kokuban) | チャット間の黒板（双方向の連絡） |
| [claude-code-context-meter](https://github.com/hatohato-lab/claude-code-context-meter) | 各チャットの容量の見える化（乗り換えどきの判断材料） |
| [claude-code-version-guard](https://github.com/hatohato-lab/claude-code-version-guard) | Claude Code 本体のバージョンの遅れの見張り |
| [kaizen-map](https://github.com/hatohato-lab/kaizen-map) | システムの地図と改善候補を1枚のHTMLに |

## License

MIT
