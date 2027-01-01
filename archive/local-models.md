# Локальные модели

Модели на своём железе под управлением фронтирных.

## Ollama по умолчанию даёт 4k контекста при памяти видеокарты меньше 24 ГБ

*2027-01-01*

Значение по умолчанию зависит от VRAM: меньше 24 ГБ это 4k, 24-48 ГБ это 32k, от 48 ГБ 256k. Для агентов, поиска и работы с кодом документация требует не меньше 64 000 токенов. Больший контекст требует больше памяти.

**Как применить:** Запустите сервер как OLLAMA_CONTEXT_LENGTH=64000 ollama serve и проверьте ollama ps: колонка CONTEXT покажет окно, PROCESSOR покажет, не ушла ли часть модели на CPU.

- [Ollama: Context length](https://docs.ollama.com/context-length)

## Claude Code можно подключить к локальной модели через Ollama

*2027-01-01*

Ollama отдаёт Anthropic-совместимый API на localhost:11434. Быстрый путь: ollama launch claude. Вручную задаются ANTHROPIC_BASE_URL и ANTHROPIC_AUTH_TOKEN=ollama. Anthropic не поддерживает запуск Claude Code на не-Claude моделях через шлюзы, так что это на ваш риск.

**Как применить:** ANTHROPIC_AUTH_TOKEN=ollama ANTHROPIC_API_KEY="" ANTHROPIC_BASE_URL=http://localhost:11434 claude --model qwen3.5, затем /status для проверки подключения.

- [Ollama: Claude Code](https://docs.ollama.com/integrations/claude-code)
- [Claude Code Docs: LLM gateway](https://code.claude.com/docs/en/llm-gateway)

## Codex CLI работает с локальными моделями через --oss (Ollama или LM Studio)

*2027-01-01*

Флаг --oss переключает Codex на локального провайдера. Провайдер выбирается через --local-provider или oss_provider в конфиге; в codex exec без выбора будет ошибка. Свои провайдеры подключаются через wire_api = "responses". Ollama советует окно не меньше 64k.

**Как применить:** Добавьте oss_provider = "ollama" в ~/.codex/config.toml и запускайте codex --oss -m gpt-oss:120b, если модель помещается в память.

- [Codex: Advanced configuration](https://learn.chatgpt.com/docs/config-file/config-advanced)
- [Ollama: Codex CLI](https://docs.ollama.com/integrations/codex)

## LM Studio тоже принимает Claude Code: сервер на порту 1234

*2027-01-01*

У LM Studio есть Anthropic-совместимый эндпоинт /v1/messages. Для Claude Code советуют модель и настройки с контекстом больше примерно 25k. Если включена обязательная авторизация, вместо заглушки нужен токен LM Studio.

**Как применить:** lms server start --port 1234, затем ANTHROPIC_BASE_URL=http://localhost:1234 ANTHROPIC_AUTH_TOKEN=lmstudio claude --model openai/gpt-oss-20b.

- [LM Studio: Claude Code](https://lmstudio.ai/docs/integrations/claude-code)

## Чтобы код не уходил в облако, отключите облачные функции Ollama

*2027-01-01*

Кроме локальных, в Ollama есть облачные модели и веб-поиск: тогда промпты обрабатываются на стороне сервиса. Режим только локально отключает и то и другое. По умолчанию сервер слушает 127.0.0.1:11434.

**Как применить:** Задайте OLLAMA_NO_CLOUD=1 или disable_ollama_cloud: true в ~/.ollama/server.json, перезапустите и найдите в логах Ollama cloud disabled: true.

- [Ollama: FAQ](https://docs.ollama.com/faq)

## llama.cpp: вызовы инструментов требуют --jinja, а шаблон модели влияет на расход

*2027-01-01*

llama-server поддерживает вызовы функций в стиле OpenAI при запуске с --jinja. Для части семейств есть родные форматы, для остальных общий обработчик (в логах Chat format: Generic), который может тратить больше токенов. Параллельные вызовы выключены по умолчанию.

**Как применить:** Запустите с --jinja, проверьте в логах формат чата; для параллельных вызовов передавайте parallel_tool_calls: true.

- [llama.cpp: function-calling.md](https://github.com/ggml-org/llama.cpp/blob/master/docs/function-calling.md)
