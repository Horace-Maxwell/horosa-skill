# Google Antigravity 接入 Horosa Skill

适用于 Antigravity App 与 Antigravity CLI（`agy`）。二者共享同一套本地 customization 配置。
前置：已完成 `uv sync`、`uv run horosa-skill install`，且 `uv run horosa-skill doctor` 通过。

仓库没有为 Antigravity 内置 `setup --client` 键；按需手工打包一个插件目录即可。

## 插件结构

```
<plugin-name>/
├── plugin.json
├── agents/<agent-name>.md        # 可选：自定义 agent
├── rules/AGENTS.md                # 可选：always-on 规则
├── skills/horosa-agent/           # 从仓库复制，含上游 AGPL 许可证文件
└── mcp_config.json
```

`mcp_config.json` 示例（stdio，精简工具面）：

```json
{
  "mcpServers": {
    "horosa": {
      "command": "uv",
      "args": [
        "run", "--directory", "<repo>/horosa-skill",
        "horosa-skill", "serve", "--transport", "stdio"
      ],
      "env": { "HOROSA_MCP_COMPACT": "1" }
    }
  }
}
```

## 安装与验证

```bash
agy plugin validate <plugin-dir>
agy plugin install <plugin-dir>
agy plugin list
agy agent
```

在 CLI 中验证（注意 `--print-timeout` 必须带单位）：

```bash
agy -p "用 horosa 起一张当前时间的奇门盘，先按 SKILL.md 澄清缺项。" --agent <agent-name> --print-timeout 120s
```

App 中在 Customizations → Installed → Custom Agents 选择对应 agent。

## 注意

- 插件里的工具名带命名空间：`<plugin-name>_<server-key>__<tool>`，例如
  `my-plugin_horosa__horosa_knowledge_search`。Hermes 等客户端的 `horosa_*` 写法在
  Antigravity 里不通用；不要把两种名字混写进同一份技能。
- 浏览器端 `antigravity.google.com` 的 Remote Agents 只能连接 Marketplace 里 OAuth 授权的插件；
  本地打包的插件要用 CLI 或桌面 App 安装。Remote Control 可以从浏览器操作本机安装的插件。
- Windows 上 `<repo>` 用正斜杠，runtime 根目录保持纯 ASCII；GUI 不继承 shell PATH，必要时写 `uv` 绝对路径。
- 复制 `skills/horosa-agent/` 时一并保留 `UPSTREAM-LICENSE-AGPL-3.0.txt` 与上游署名。
