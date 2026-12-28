# Поставить в Codex

Скопируйте навык, команды для Mac и Linux:

```bash
git clone https://github.com/mpdata-dev/wb-ozon-seller-analyst
mkdir -p ~/.agents/skills
cp -R wb-ozon-seller-analyst/skills/seller-analyst ~/.agents/skills/
```

Добавьте в `~/.codex/config.toml` блоки своих площадок:

```toml
[mcp_servers.wildberries]
command = "uvx"
args = ["--from", "marketplaces-mcp-ru==0.10.0", "wb-mcp"]
env = { WB_API_TOKEN = "ваш токен", MARKETPLACE_MCP_HOME = "/Users/вы/.seller-analyst" }

[mcp_servers.ozon]
command = "uvx"
args = ["--from", "marketplaces-mcp-ru==0.10.0", "ozon-mcp"]
env = { OZON_CLIENT_ID = "ваш Client ID", OZON_API_KEY = "ваш ключ", MARKETPLACE_MCP_HOME = "/Users/вы/.seller-analyst" }

[mcp_servers.mpdata]
url = "https://api.mpdata.dev/mcp"
```

Чтобы сравнить товар с конкурентами, войдите командой `codex mcp login mpdata`.

- Токен берите с доступом «Только чтение», а ключ Ozon с ролью «Admin read only»: с ними менять магазин нельзя.
- Токен и ключи лежат в этом файле открытым текстом, поэтому никому его не пересылайте.
- В `MARKETPLACE_MCP_HOME` укажите новую пустую папку: тогда программа возьмёт ключи именно этого магазина.
- Рекламу Ozon подключайте в Claude Code: её ключ разрешает менять кампании, а там плагин такие попытки отклоняет.

Начните новый разговор и спросите: «Почему упали продажи?»
