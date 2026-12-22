<a name="readme-top"></a>

[简体中文](./README.md) · [English](./README_EN.md) · **繁體中文** · [日本語](./README_JA.md) · [한국어](./README_KO.md) · [Tiếng Việt](./README_VI.md)

<div align="center">

<img src="./docs/assets/readme/hero-zh-light.svg" alt="Horosa Skill — 120 個真技法，任何 AI 都能在你自己的電腦上呼叫" width="100%" />

### 地表最強全能玄學術數Skill
### 把星闕（Horosa）的 120 個占星與術數技法，交給任何 AI 在你自己的電腦上呼叫。

</div>

> 本頁是精簡版。完整說明、全部技法清單與疑難排解請看 [简体中文完整版](./README.md) 或 [English](./README_EN.md)。

## 這是什麼

Horosa Skill 是一個本機優先的 MCP 伺服器與命令列工具。它不是自己另寫一套簡化排盤，而是把星闕桌面版的完整引擎打包給 AI 用：

- **120 個真技法**：西洋本命 / 推運 / 卜卦 / 擇日、八字、紫微斗數、大六壬、奇門遁甲、太乙、金口訣、三式合一、六爻、河洛理數、全部 14 種神數、塔羅等。
- **與桌面版逐字一致**：排盤結果與星闕桌面版逐值對齊，有八千多條離線測試把關。
- **全在本機、免費**：引擎跑在你的電腦上，出生資料不送到任何遠端服務。
- **AI 不准手算**：AI 只能根據引擎算出的盤面解讀；缺出生時間、地點、流派等關鍵設定時，工具會先要求 AI 問你。
- **可追溯**：每次起盤都附技法出處卡，典籍引文附來源，解讀可以逐句對照盤面事實核驗。
- **自動存檔、可出報告**：每次分析都存成可檢索的本機紀錄，能匯出 DOCX / PDF 報告與星闕原版樣式的盤圖。

繁體輸出：在 Claude Desktop 擴充或 Claude Code 外掛設定裡勾「繁體中文輸出」，或設定環境變數 `HOROSA_OUTPUT_SCRIPT=zh-Hant`（香港字形用 `zh-Hant-HK`）。

## 安裝

**Claude Code 一行裝外掛：**

```
/plugin marketplace add Horace-Maxwell/horosa-skill
/plugin install horosa@horosa-skill
```

**只裝 AI 技能說明（各家 agent 通用）：**

```bash
npx skills add Horace-Maxwell/horosa-skill
```

技能只教 AI 怎麼呼叫；技法本身仍要用上面的外掛或下面的 setup 安裝。

**其他客戶端**：先裝 [uv](https://docs.astral.sh/uv/)，再一行完成設定（會下載約 730 MB 的離線 runtime，支援 macOS arm64 與 Windows x64）：

```bash
uvx horosa-skill setup --client claude-desktop   # 也可換成 cursor / codex / vscode / gemini / windsurf / cline / zed …
```

**完全不想安裝**：ChatGPT 裡有託管版 [星闕外掛](https://chatgpt.com/plugins/plugin_asdk_app_6aee791ab12481918a546e97d0d69a2b)，免費、免註冊，提供 23 個常用排盤工具。其他支援遠端 MCP（Streamable HTTP）的客戶端，伺服器網址填 `https://mcp.horosa.org/mcp` 就能直接用同一個服務。

## 給 AI 的入口

- AI 呼叫策略：[`skills/horosa-agent/SKILL.md`](./skills/horosa-agent/SKILL.md)
- 給大模型讀的索引：[`llms.txt`](./llms.txt)
- 不確定用哪個技法：呼叫 `horosa_agent_guidance` 或 `horosa_dispatch`；同一問題想多技法互證：`horosa_hecan`

## 授權

本倉庫以 `GNU AGPL-3.0-only` 發布（見 [LICENSE](./LICENSE)）。內附的三個第三方 `ken` 引擎依其各自的 MIT 授權使用。
