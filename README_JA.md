<a name="readme-top"></a>

[简体中文](./README.md) · [English](./README_EN.md) · [繁體中文](./README_ZH_HANT.md) · **日本語** · [한국어](./README_KO.md) · [Tiếng Việt](./README_VI.md)

<div align="center">

<img src="./docs/assets/readme/hero-en-light.svg" alt="Horosa Skill — 122 の本物の占術を、どの AI からでも手元のマシンで" width="100%" />

### 地表最強全能玄学術数Skill
### 星闕（Horosa）の占星術・東洋占術 122 種を、どの AI からでも自分のマシン上で呼び出せる MCP サーバー。

</div>

> このページは要約版です。全技法の一覧、詳しい手順、トラブルシューティングは [English](./README_EN.md) または [简体中文](./README.md) の完全版をご覧ください。

## これは何か

Horosa Skill はローカルファーストの MCP サーバー兼 CLI です。簡易版の計算機を作り直すのではなく、星闕デスクトップ版の本物のエンジンを AI 向けにまとめています。

- **122 種の本物の占術**：西洋占星術（出生図・予測・ホラリー・エレクション）、四柱推命（八字）、紫微斗数、大六壬、奇門遁甲、太乙神数、金口訣、三式合一、六爻（断易）、河洛理数、14 種の神数、タロットなど。
- **デスクトップ版と同じ結果**：出力は星闕デスクトップ版と値単位で一致し、8,000 件を超えるオフラインテストで検証しています。
- **すべてローカル・無料**：エンジンは手元のマシンで動き、出生データを外部サービスに送りません。
- **AI に手計算させない**：AI はエンジンが出した盤面だけを根拠に読み解きます。出生時刻・場所・流派などの重要な設定が足りないときは、ツールが AI に「先にユーザーへ確認する」よう求めます。
- **検証できる**：毎回の結果に技法の出典カードが付き、古典の引用には出典があり、読み解きを盤面の事実と一文ずつ照合できます。
- **自動保存とレポート**：分析はすべて検索可能なローカル記録として残り、DOCX / PDF レポートや星闕オリジナル様式のチャート図を出力できます。

出力は中国語（簡体字が既定、繁体字も可）です。日本語での解説は、呼び出し側の AI がこの出力を読んで行います。

## インストール

**Claude Code のプラグインとして：**

```
/plugin marketplace add Horace-Maxwell/horosa-skill
/plugin install horosa@horosa-skill
```

**エージェント用スキルだけを入れる（各種エージェント共通）：**

```bash
npx skills add Horace-Maxwell/horosa-skill
```

スキルは AI に呼び出し方を教えるだけです。占術そのものは上のプラグインか下の setup で入れてください。

**その他のクライアント**：[uv](https://docs.astral.sh/uv/) を入れてから、1 コマンドで設定します（約 730 MB のオフライン runtime をダウンロード。macOS arm64 と Windows x64 に対応）。

```bash
uvx horosa-skill setup --client claude-desktop   # cursor / codex / vscode / gemini / windsurf / cline / zed なども可
```

**何もインストールしたくない場合**：ChatGPT 上のホスト版 [Horosa 星闕プラグイン](https://chatgpt.com/plugins/plugin_asdk_app_6aee791ab12481918a546e97d0d69a2b) が無料・登録不要で使えます（よく使う 23 ツール）。リモート MCP（Streamable HTTP）に対応したクライアントなら、サーバー URL に `https://mcp.horosa.org/mcp` を入れるだけで同じサービスを使えます。

## AI 向けの入口

- AI の呼び出し方針：[`skills/horosa-agent/SKILL.md`](./skills/horosa-agent/SKILL.md)
- LLM 向け索引：[`llms.txt`](./llms.txt)
- どの技法を使うか迷ったら `horosa_agent_guidance` か `horosa_dispatch`、複数の技法で同じ質問を突き合わせるなら `horosa_hecan`

## ライセンス

本リポジトリは `GNU AGPL-3.0-only` で公開しています（[LICENSE](./LICENSE)）。同梱の第三者製 `ken` エンジン 3 つは、それぞれの MIT ライセンスに従って使用しています。
