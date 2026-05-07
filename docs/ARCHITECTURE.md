# Architecture — KINO-CONSTRUCTOR v2.0

## Поток данных

```
┌────────────┐    INTERRUPT    ┌──────────┐  INTERRUPT (дни)  ┌──────────┐    INTERRUPT
│Screenwriter│ ──────────────▶ │ Prompter │ ────────────────▶ │ Organizer│ ──────────▶ Assembler ─▶ SEO ─▶ END
└────────────┘    approve      └──────────┘   автор в OpenArt └──────────┘   approve
     │                              │              │                │           │            │
     ▼                              ▼              ▼                ▼           ▼            ▼
script.json                    prompts.md     downloads/         manifest.json  *.fcpxml    seo.json
                                                 + A-Roll                       assemble.py
```

## Решения, принятые при реализации

| Тема | Решение | Обоснование |
|------|---------|-------------|
| ID моделей | Конфигурируемы через `.env`, дефолты — реальные ID (`gemini-2.5-pro`, `claude-sonnet-4-6`, `claude-opus-4-7`) | Названия из ТЗ ("Gemini 3.1 Pro Deep Think") не существуют как API-идентификаторы |
| TTL чекпоинтов | 180 дней (вместо 30 в ТЗ) | Граф может стоять на паузе пока автор в отпуске |
| HITL-механика | Гибрид: `kino approve` для быстрого ОК + редактирование `script.json`/`manifest.json` на диске для правок | Закрывает оба пользовательских сценария |
| Источник истины | MongoDB (через LangGraph `MongoDBSaver`); диск — зеркало для ручной правки | Чекпоинтер требуется LangGraph; диск нужен автору для редактирования в IDE |
| FCPXML | Версия 1.10, генерируется без внешних зависимостей через `xml.etree` | Работает в CI без установленного Resolve |
| Resolve API | Шаблон Python-скрипта в `templates/davinci_assemble.py.tmpl` | Запускается на машине автора, когда Resolve открыт |
| Few-shot для Prompter | Берётся из `prompt_library` MongoDB при каждом вызове | Согласно ТЗ §5.2 |
| Forbidden vocab | Принудительно дописывается в `negative` каждого промпта | Защита от LLM, который "забыл" часть стоп-слов |

## Ключевые контракты

Все межагентные данные — Pydantic-схемы в `graph/state.py`:
- `ScriptSchema` — выход Screenwriter (StudioBinder JSON).
- `PromptBlock[]` — выход Prompter.
- `AssetManifest` — выход Organizer.
- `TimelineOutput` — выход Assembler (пути к артефактам).
- `SEOPackage` — выход SEO.

## Что НЕ реализовано (требует среды/решения)

- **`web_search` инструмент в SEO-агенте.** Anthropic native web_search требует
  активацию на ключе. Скелет агента готов; включить инструмент — однострочное
  изменение в `agents/seo_agent.py` (передать `tools=[{"type": "web_search_20250305"}]`).
- **LangSmith-трейсинг.** Включается через `.env` (`LANGCHAIN_TRACING_V2=true`),
  кода не требует.
- **DaVinci Resolve runtime-тесты.** Невозможны в headless-окружении.
  FCPXML и шаблон скрипта проверены тестами; финальный прогон — на машине автора.

## Как запустить

```bash
python3.12 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env  # заполнить ключи
pytest -q              # юнит-тесты, не требуют сети
kino new --topic "Character Consistency"
```
