# Google Antigravity 接入 Horosa Skill

适用于 Antigravity App 与 Antigravity CLI（`agy`）。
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
agy agents
```

在 CLI 中验证（`--print-timeout` 写成 `120s` 这样带单位的时长；缺省 `0s` 表示不限时）：

```bash
agy -p "用 horosa 起一张当前时间的奇门盘，先按 SKILL.md 澄清缺项。" --agent <agent-name> --print-timeout 120s
```

App 中在 Customizations → Installed → Custom Agents 选择对应 agent。

## 注意

- 插件里的 MCP 服务器名带插件命名空间：`<plugin-name>_<server-key>`（例如 `my-plugin_horosa`）。
  工具按需加载（缺省）时，模型经内置的 `call_mcp_tool` 按服务器名 + 工具名调用；预加载时工具以
  `mcp_<服务器名>_<工具名>` 出现。不要把别的客户端里看到的带前缀工具名写死进技能。
- 浏览器端的 Remote Agents 只带 Marketplace 里的插件；本地打包、跑本机 stdio 服务器的插件不会带到
  远程会话，要用 CLI 或桌面 App 安装。Remote Control 可以从浏览器操作本机安装的插件。
- Windows 上 `<repo>` 用正斜杠，runtime 根目录保持纯 ASCII；GUI 不继承 shell PATH，必要时写 `uv` 绝对路径。
- 复制 `skills/horosa-agent/` 时一并保留 `UPSTREAM-LICENSE-AGPL-3.0.txt` 与上游署名。
