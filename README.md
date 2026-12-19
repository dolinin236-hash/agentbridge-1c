[Сайт, тарифы и документация: https://github.com/dolinin236-hash/agentbridge-1c](https://github.com/dolinin236-hash/agentbridge-1c)

# AgentBridge 1С — MCP-сервер для 1С:Предприятие

mcp-name: io.github.dolinin236-hash/agentbridge-1c

ИИ-агент (Claude Desktop, Cursor, n8n и любой MCP-клиент) отвечает на вопросы по данным вашей 1С: остатки, продажи, реализации, задолженность контрагентов. Сервер только читает данные, а сама 1С отвечает по вашему HTTP-сервису внутри вашего контура.

**English:** AgentBridge 1C is a read-only MCP server exposing 1C:Enterprise data (counterparties, stock balances, sales summaries, sales documents, debts) to AI agents such as Claude Desktop, Cursor or n8n. Free tier: 200 tool calls/month.

## Возможности

| Инструмент | Что возвращает |
|---|---|
| `counterparties_search` | Контрагенты по части наименования или ИНН: имя, ИНН, КПП |
| `stock_balance` | Остатки товаров на складах с фильтром по номенклатуре и складу |
| `sales_summary` | Выручка и число реализаций за период, топ контрагентов |
| `documents_list` | Реализации за период: номер, дата, контрагент, сумма, проведение |
| `debts_summary` | Сальдо расчётов с покупателями и поставщиками |

Все инструменты помечены `readOnlyHint: true`: агент не может изменить базу.

## Установка

1. Установите пакет (Python 3.11+):

   ```bash
   pip install agentbridge-1c
   ```

2. Установите HTTP-сервис в 1С по инструкции из папки [`onec/`](onec/README.md): добавьте шаблоны `ping`, `counterparties`, `stock`, `sales`, `documents`, `debts` и токен `X-Bridge-Token`. Запросы — только чтение.

3. Добавьте сервер в конфигурацию MCP-клиента. Пример для Claude Desktop (`claude_desktop_config.json`):

   ```json
   {
     "mcpServers": {
       "agentbridge-1c": {
         "command": "agentbridge-1c",
         "env": {
           "ONEC_BASE_URL": "http://1c-server/base/hs/agentbridge/",
           "ONEC_TOKEN": "ваш-токен",
           "AGENTBRIDGE_LICENSE_KEY": "ключ-тарифа"
         }
       }
     }
   }
   ```

   Без ключа работает бесплатный тариф «Старт» — 200 вызовов в месяц. Ключ активации («Бизнес» — 20 000 вызовов/мес, «Компания» — 1 000 000 вызовов/мес) выдаётся после оплаты на [сайте](https://github.com/dolinin236-hash/agentbridge-1c).

Для HTTP-режима (n8n, удалённые агенты) доступна команда `agentbridge-1c-gateway` — эндпоинт `POST /mcp` с Bearer-токеном `AGENTBRIDGE_GATEWAY_TOKEN`.

## Переменные окружения

| Переменная | Обязательно | Назначение |
|---|---|---|
| `ONEC_BASE_URL` | да | Адрес HTTP-сервиса 1С, например `http://1c-server/base/hs/agentbridge/` |
| `ONEC_TOKEN` | да | Токен из модуля HTTP-сервиса 1С |
| `AGENTBRIDGE_LICENSE_KEY` | нет | Ключ тарифа; пусто — бесплатные 200 вызовов/мес |
| `AGENTBRIDGE_STATE_DIR` | нет | Папка для `usage.json` и `audit.jsonl` (по умолчанию `~/.agentbridge`) |
| `ONEC_TIMEOUT` | нет | Таймаут запроса к 1С, секунды (по умолчанию 15) |
| `AGENTBRIDGE_GATEWAY_TOKEN` | для шлюза | Bearer-токен HTTP-шлюза |

## Как это работает

```
MCP-клиент ──stdio/HTTPS──► AgentBridge ──GET + X-Bridge-Token──► HTTP-сервис 1С ──► только чтение
```

- Каждый вызов агента записывается в `audit.jsonl`: инструмент, аргументы, статус, длительность.
- Учёт лимита — в `usage.json`; при превышении агент получает понятное сообщение об ошибке.
- Пользователь 1С должен иметь права только на просмотр.
- Данные не передаются разработчику: сервер работает локально или на вашем сервере.

## LLM-инструкция по установке

Файл [llms-install.md](llms-install.md) — краткая инструкция для ИИ-агентов, которые устанавливают сервер.

## Каталоги MCP

[![AgentBridge 1C MCP server](https://glama.ai/mcp/servers/dolinin236-hash/agentbridge-1c/badges/score.svg)](https://glama.ai/mcp/servers/dolinin236-hash/agentbridge-1c)

## Лицензия

Проприетарное ПО: бесплатно до 200 вызовов в месяц, далее — по подписке. Подробности в [LICENSE](LICENSE) и на [сайте](https://github.com/dolinin236-hash/agentbridge-1c).
