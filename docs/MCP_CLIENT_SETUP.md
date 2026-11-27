# MIRA MCP Client Setup Guide (D22)

> **Safety Note:** Copy these snippets manually into your client config or back up your existing config first. MIRA never overwrites existing client configurations automatically.

Replace `/ABS/PATH/TO/mira-mcp-server` with the built binary path (e.g. `mira/native/target/debug/mira-mcp-server` or `release/mira-mcp-server`).

## Claude Desktop / Cursor / VS Code MCP (`mcpServers`)

```json
{
  "mcpServers": {
    "mira-intelligence": {
      "command": "/ABS/PATH/TO/mira-mcp-server",
      "env": {
        "MIRA_IPC_SOCKET": "/tmp/mira-daemon.sock",
        "MIRA_IPC_TOKEN": "mira-local-dev-token"
      }
    }
  }
}
```

## Codex (`~/.codex/config.toml`)

```toml
[mcp_servers.mira_intelligence]
command = "/ABS/PATH/TO/mira-mcp-server"
args = []

[mcp_servers.mira_intelligence.env]
MIRA_IPC_SOCKET = "/tmp/mira-daemon.sock"
MIRA_IPC_TOKEN = "mira-local-dev-token"
```
