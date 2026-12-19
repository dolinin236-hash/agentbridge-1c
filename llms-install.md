# Установка AgentBridge 1С (MCP-сервер)

AgentBridge 1С — MCP-сервер только для чтения, который отдаёт ИИ-агенту данные из 1С: контрагентов, остатки, продажи, реализации, задолженность. Сайт: https://github.com/dolinin236-hash/agentbridge-1c

## Шаги

1. Убедитесь, что есть Python 3.11+.
2. Установите пакет: `pip install agentbridge-1c`.
3. Если сервер 1С ещё не настроен — попросите администратора установить HTTP-сервис по инструкции `onec/README.md` из репозитория https://github.com/dolinin236-hash/agentbridge-1c. Нужны адрес вида `http://host/base/hs/agentbridge/` и токен `X-Bridge-Token`.
4. Добавьте MCP-сервер в конфигурацию клиента:

```json
{
  "mcpServers": {
    "agentbridge-1c": {
      "command": "agentbridge-1c",
      "env": {
        "ONEC_BASE_URL": "http://1c-server/base/hs/agentbridge/",
        "ONEC_TOKEN": "ТОКЕН_ИЗ_1С",
        "AGENTBRIDGE_LICENSE_KEY": ""
      }
    }
  }
}
```

5. Проверьте: вызовите инструмент `stock_balance` с `{"limit": 3}`. Если вернулся JSON с остатками — всё работает.
6. Без ключа доступно 200 вызовов в месяц. Ключ тарифа «Бизнес» или «Компания» выдаётся на сайте https://github.com/dolinin236-hash/agentbridge-1c и вставляется в `AGENTBRIDGE_LICENSE_KEY`.

## Правила

- Сервер только читает данные; инструменты помечены `readOnlyHint: true`.
- Не просите пользователя вставлять токены в чат — только в конфигурацию клиента.
- При ошибке «Нет связи с 1С» проверьте `ONEC_BASE_URL` и доступность 1С.
