# KINO-CONSTRUCTOR v2.0

Мультиагентная система-ассистент для B2B-видеопродакшена.
Автоматизирует рутину (сценарий, промпты, организация файлов, сборка таймлайна, SEO),
оставляя автору полный творческий контроль над ИИ-генерациями в OpenArt.

## Фундаментальный принцип

Система **НЕ** генерирует визуальный контент. Автор создаёт все ИИ-генерации
вручную в OpenArt — это и есть контент канала. Поэтому система работает по
принципу «до и после»:

```
Screenwriter → [INTERRUPT] → Prompter → [INTERRUPT: автор работает в OpenArt]
            → Organizer → [INTERRUPT] → Assembler → SEO → END
```

## Установка

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
# Заполни ключи в .env
```

## Использование

```bash
# 1. Новый эпизод: генерация сценария + промптов
kino new --topic "Character Consistency"

# 2. Утвердить сценарий после редактирования
kino approve --episode <id> --stage script

# 3. После работы в OpenArt: возобновить с папкой ассетов
kino resume --episode <id> --media /path/to/folder

# 4. Подтвердить маппинг ассетов
kino approve --episode <id> --stage assets

# 5. Перегенерировать SEO-метаданные
kino seo --episode <id>

# 6. Список всех эпизодов
kino status

# 7. Обратная связь по промпту (для обучения)
kino feedback --episode <id> --prompt-id <pid> --used-as-is
```

## Структура

См. [`CLAUDE.md`](./CLAUDE.md) — манифест для Claude Code Dispatch Mode и
описание архитектуры.

## Стоимость

~$2.25/эпизод (LLM API). Без учёта подписки OpenArt.
