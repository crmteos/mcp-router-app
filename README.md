# MCP LLM Router (Mistral App)

Роутер LLM як Mistral App: агрегує LLM-провайдерів у керованій базі Postgres
і віддає їх агентам через **MCP-шлюз** та **OpenAI-сумісний API**.

## Можливості (модуль `api`)

- **MCP-шлюз** на `/mcp` (Streamable HTTP, stateless, JSON): інструменти
  `list_models`, `list_providers`, `chat_completion`. Публічно: `https://<app>/api/mcp`.
- **OpenAI-сумісний API** під `/api/v1`:
  - `GET /api/v1/models` — моделі з БД (провайдер, context window, стан)
  - `POST /api/v1/models` — реєстрація/оновлення моделі
  - `POST /api/v1/models/completions` — completion: `model: "auto"` або конкретний id;
    вибір за пріоритетом провайдера з failover (мережеві помилки, 4xx/5xx, 429)
  - `GET /api/v1/providers`, `POST /api/v1/providers` — реєстр провайдерів
- **Postgres** (керований) з таблицями `router_providers`, `router_models`
  та Alembic-міграцією (гілка `mcp_router`).
- Ключ провайдера зберігається в БД лише як **ім'я змінної оточення**
  (`api_key_env`); сам ключ читається з env під час запиту до апстріму.

## Реєстрація провайдера (приклад)

Приклад реєстрації провайдера та моделі (через HTTP-запит до `/api/v1/providers`
та `/api/v1/models`, наприклад з `httpx` або будь-якого HTTP-клієнта):

```json
{
  "name": "openrouter-free",
  "base_url": "https://openrouter.ai/api/v1",
  "api_key_env": "OPENROUTER_API_KEY",
  "priority": 10
}
```

```json
{
  "provider_name": "openrouter-free",
  "model_id": "deepseek/deepseek-chat-v3-0324:free",
  "context_window": 64000
}
```

`OPENROUTER_API_KEY` (та інші ключі провайдерів) додайте в Secrets/змінні
середовища застосунку в Studio — у код вони не потрапляють.

## Підключення агентів

MCP-клієнт:

```json
{ "mcpServers": { "mcp-router": { "type": "http", "url": "https://<app>/api/mcp" } } }
```

Completion-агент (наприклад, `../mcp-router-agent`): `MCP_ROUTER_BASE_URL=https://<app>/api/v1`.

## Локально

```bash
bun install && bash tools/install.sh
bash tools/db.sh migrate          # потрібен запущений Docker (Postgres)
bash tools/uv.sh run --all-packages uvicorn api.main:app --port 3000
```

Тести: `bash tools/uv.sh run --all-packages python -m pytest apps/api/tests -q`.

## Деплой

```bash
mistral login
mistral deploy --organization <org> [--workspace <ws>]
```

Деплой будує запушений коміт з `origin`; перший деплой створює керовану
базу Postgres і віддає її connection settings модулю `api`.
