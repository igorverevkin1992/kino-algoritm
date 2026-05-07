# CLAUDE.md — KINO-CONSTRUCTOR v2.0

Манифест для Claude Code Dispatch Mode. Описывает архитектуру, инварианты
и контракт между агентами.

## Фундаментальный принцип

Система — **ассистент**, не замена. Визуальную генерацию делает автор вручную
в OpenArt; это и есть контент канала. Из архитектуры удалены:
Storyboard Agent, Animator Agent, прямые вызовы Kling/Veo/Seedance/Nano Banana,
Playwright MCP, Circuit Breaker / Fallback Matrix.

## Топология агентов (4 + 1 точка ручного контроля)

```
START → Screenwriter → [INTERRUPT: approve script]
      → Prompter     → [INTERRUPT: author in OpenArt + A-Roll, длится дни]
      → Organizer    → [INTERRUPT: approve mapping]
      → Assembler    → SEO Agent → END
```

| Агент       | Модель (default)        | Ответственность                                |
| ----------- | ----------------------- | ---------------------------------------------- |
| Screenwriter| `gemini-2.5-pro`        | AV-сценарий 1300–1500 слов в формате StudioBinder |
| Prompter    | `claude-sonnet-4-6`     | Промпты под OpenArt в конструктивистском стиле |
| Organizer   | `claude-sonnet-4-6`     | Сортировка/переименование/маппинг ассетов      |
| Assembler   | `claude-opus-4-7`       | FCPXML 1.10 + Python-скрипт для DaVinci Resolve|
| SEO         | `claude-sonnet-4-6`     | Метаданные YouTube                             |

Все ID моделей конфигурируемы через `.env`.

## Состояние графа (`GraphState`)

```python
episode_id: str             # UUID4
topic: str
phase: Phase                # script | prompts | manual_work | organizing | assembly | seo | done
script: ScriptSchema | None
prompts: list[PromptBlock]
media_folder: Path | None
asset_manifest: AssetManifest | None
timeline_output: TimelineOutput | None
seo_package: SEOPackage | None
author_notes: str
```

## Персистентность

- **MongoDBSaver** (LangGraph): чекпоинты на каждом interrupt.
- TTL чекпоинтов — **180 дней** (не 30, чтобы автор мог уехать в отпуск).
- Коллекции: `style_guide`, `character_vault`, `prompt_library`, `episodes`, `checkpoints`.

## Human-in-the-loop: два пути

1. **Быстрый**: `kino approve --episode {id} --stage {script|prompts|assets}`
2. **С правкой**: автор редактирует `projects/{id}/script.json` → `kino resume`
   подхватывает изменения с диска перед продолжением.

## Конструктивистский словарь стиля (источник истины: `templates/style_guide.yaml`)

- Положительный: `chiaroscuro, tungsten 3200K, dutch angle, industrial gray,
  pure red accents, gobo projection, negative fill`
- Негативный: `neon, cyberpunk, plastic skin, glossy, HDR glow, lens flare,
  anime, watermark`

## Контракты выходов (Pydantic — единственный источник истины)

См. `src/kino_constructor/graph/state.py`. Все агенты возвращают валидируемые
JSON-объекты; никаких сырых строк.

## CLI

| Команда                       | Назначение                              |
| ----------------------------- | --------------------------------------- |
| `kino new --topic ...`        | Новый эпизод (Screenwriter+Prompter)    |
| `kino approve --stage ...`    | Подтверждение interrupt                 |
| `kino resume --media ...`     | Возобновление после OpenArt             |
| `kino seo --episode ...`      | Перегенерация SEO                       |
| `kino status`                 | Список эпизодов и фаз                   |
| `kino feedback ...`           | Отметить промпт как успешный            |

## Структура проекта

```
src/kino_constructor/
├── cli.py                    # Typer CLI
├── config.py                 # Settings из .env
├── graph/
│   ├── state.py              # Pydantic схемы
│   ├── nodes.py              # Узлы графа
│   └── builder.py            # StateGraph + interrupt
├── agents/
│   ├── screenwriter.py
│   ├── prompter.py
│   ├── organizer.py
│   ├── assembler.py
│   └── seo_agent.py
├── tools/
│   ├── file_organizer.py     # ffprobe, переименование
│   └── resolve_bridge.py     # FCPXML + DaVinci API
└── memory/
    ├── mongo.py              # Подключение и фабрика коллекций
    ├── checkpointer.py       # MongoDBSaver wrapper для LangGraph
    ├── character_vault.py
    └── prompt_library.py
templates/
├── style_guide.yaml
└── davinci_assemble.py.tmpl  # Скрипт-шаблон для Resolve
tests/
├── test_agents/
├── test_graph/
└── golden/
```

## Инварианты

1. Ни один агент не вызывает API визуальной генерации.
2. Каждый interrupt имеет соответствующее действие в CLI для возобновления.
3. Все артефакты эпизода сохраняются на диск в `projects/{episode_id}/`
   и в MongoDB (источник истины — Mongo, диск — для редактирования автором).
4. Переименование ассетов: `sc{NN}_{type}_{seq}.{ext}` (NN — номер сцены,
   type ∈ {still, clip, aroll, audio}, seq — порядковый номер).
5. FCPXML — версия 1.10.
