# Hermes Agent 接入 Horosa Skill

前置：已完成 `uv sync` 与 `uv run horosa-skill install`，且 `uv run horosa-skill doctor` 通过。

Hermes 的 MCP 注册和技能是按 profile 隔离的，推荐只写入目标 profile，不碰全局配置。
下文用 `<profile-dir>` 表示该 profile 目录：

- Windows：`%LOCALAPPDATA%\hermes\profiles\<profile>`
- macOS / Linux：`~/.local/share/hermes/profiles/<profile>`

## 1. 安装 agent 技能

把仓库的 `skills/horosa-agent/` 复制到该 profile 的 `skills/` 下：

```bash
cp -R <repo>/skills/horosa-agent <profile-dir>/skills/horosa-agent
```

Windows PowerShell：

```powershell
Copy-Item -Recurse <repo>\skills\horosa-agent <profile-dir>\skills\horosa-agent
```

仓库里的 `skills/horosa-agent/SKILL.md` 是策略源；不要改副本里的调用约定。

## 2. 注册 MCP（profile 级 `config.yaml`）

在 `<profile-dir>/config.yaml` 加入：

```yaml
mcp_servers:
  horosa:
    command: uv
    args:
      - run
      - --directory
      - <repo>/horosa-skill
      - horosa-skill
      - serve
      - --transport
      - stdio
    env:
      HOROSA_MCP_COMPACT: '1'
    connect_timeout: 90.0
    enabled: true
```

stdio 由 Hermes 在会话启动时拉起，不需要常驻 `serve` 进程。`HOROSA_MCP_COMPACT=1`
暴露精简工具面（含 `horosa_tool_run`），适合上下文预算有限的 agent。

## 3. 验证

```bash
hermes -p <profile> status
hermes -p <profile> chat -q "用 horosa 起一张当前时间的奇门盘，按 SKILL.md 的澄清闸门先问缺项。"
```

## 注意

- Windows 上 `<repo>` 用正斜杠（`C:/path/to/horosa-skill/`），runtime 根目录保持纯 ASCII。
- 工具名仍以 `horosa_*` 出现；不需要改技能里的工具名。
- 只影响指定 profile；不要写到默认 profile 或全局 MCP 列表。
- 本机浏览器里的 Antigravity 插件与 Hermes profile 是两套独立注册，各自保留 AGPL 许可证文件。
