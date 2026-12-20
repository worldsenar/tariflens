# TarifLens — Развёрнутый план проекта (Release 1 & Release 2)

**Название:** `TarifLens — Benchmarking Small Language Models for Energy Tariff Document Intelligence`  
**Позиционирование:** *Evidence-based document intelligence & regulatory decision support pipeline for German electricity tariffs, combining structured LLM extraction, deterministic verification/business rules, RAG with metadata filtering, and GPU inference optimization.*

---

## 1. Цели и ключевые принципы

Проект решает реальную бизнес-задачу немецкого энергорынка (аналог мониторинга `Preisblatt` в CRM): при выходе новой версии тарифного документа система автоматически извлекает условия, проверяет их достоверность по первоисточнику, детерминированно вычисляет финансовые изменения и риски, подтягивает релевантные положения из нормативной базы (AGB / EnWG / внутренние инструкции) и готовит отчёт для подтверждения человеком (**Human-in-the-loop**).

**Инженерный принцип (Tech-Scouting):**
Мы не доказываем заранее, что «LLM или RAG всегда лучше». Мы экспериментально измеряем:
- где регулярные выражения (`Regex`) справляются лучше или хуже малой LLM (`Qwen3-4B`);
- где `Full Context + Prefix Caching` выигрывает или проигрывает у `RAG`;
- при каком размере контекста `Full Context` упирается в VRAM / латентность;
- как три уровня кеширования влияют на `TTFT`, `P50/P95` и долю повторно использованных токенов.

### Жёсткие ограничения скоупа (что сознательно НЕ делаем)
- Без LangChain / LangGraph и без автономных ReAct-агентов (управляемый пайплайн с вероятностным извлечением и детерминированной валидацией/арифметикой).
- Одна модель: `Qwen/Qwen3-4B-Instruct-2507`.
- Один бизнес-процесс (немецкие тарифы электроэнергии `Preisblatt` + AGB/инструкции).
- Без PostgreSQL, Redis, Kubernetes, отдельной векторной БД (хватает `SQLite + SQLAlchemy` и `FAISS`).
- Без React/фронтенда, OCR, fine-tuning и без публичных туннелей из Colab (`ngrok` и т.п. запрещены ToS Colab).

---

## 2. Архитектура (2 контура)

```text
Контур 1: Document Comparison (БЕЗ RAG)
PDF V1 + PDF V2
   │
   ▼
PDF Parsing (pdfplumber / PyMuPDF) + Document Cache
   │
   ├──► Baseline: Regex Extractor ──────────────────────┐
   └──► LLM Extractor (Qwen3-4B via vLLM)               │
           │                                            │
           ▼                                            │
        Pydantic Schema + Evidence Tracking (Python)    │
        [verified | needs_review | not_present |        │
         ambiguous | extraction_failed]                 │
           │                                            ▼
           ▼                                    Evaluation (Regex vs LLM)
        Deterministic Diff + Business Rules + Annual Cost Impact (Python)
           │
           ▼
Контур 2: Regulatory & Policy Decision Support (С RAG)
   │
   ▼
RAG Search (FAISS + Multilingual E5 + Metadata Filtering + Retrieval Cache)
[Корпус: AGB, StromGVV / §41 EnWG, внутренние CRM-инструкции]
   │
   ▼
Evidence-Grounded Impact Summary + Abstention (если нет данных)
   │
   ▼
Human Review Report + SQLite Analytics + JSONL Metrics
```

---

## 3. Технологический стек

| Слой | Технология |
|---|---|
| Язык и API | Python 3.11+, FastAPI, Pydantic v2 |
| LLM и инференс | `Qwen/Qwen3-4B-Instruct-2507` + `vLLM` (OpenAI-совместимый клиент, `LLM_BASE_URL` в `.env`) |
| Парсинг PDF | `pdfplumber` / `PyMuPDF` (`fitz`) |
| RAG | `FAISS` + `intfloat/multilingual-e5-small` (или `base`) + фильтрация метаданных |
| Хранение и аналитика | `SQLite` + `SQLAlchemy` + технические логи `JSONL` (без PII и полных текстов клиентов) |
| Кеширование (3 уровня) | 1) Document Cache (хеш PDF + версия парсера)<br>2) Retrieval Cache (инвалидация при смене базы)<br>3) vLLM Automatic Prefix Caching (`--enable-prefix-caching`, `--enable-prompt-tokens-details`, поле `usage.prompt_tokens_details.cached_tokens`) |
| Оценка и графики | `Pandas`, `Matplotlib`, `pytest` |
| Упаковка | `Dockerfile`, `docker-compose.yml` (независимость от Colab) |

---

## 4. RELEASE 1 — Document Intelligence Core & Extraction Evaluation

**Цель Релиза 1:** получить самостоятельный, законченный, воспроизводимый и измеренный проект первого контура. Уже после Этапа 3 проект можно показывать в портфолио и на собеседованиях.  
**Ориентир по времени:** ~10–14 часов.

### Этап 1. Feasibility & Colab Inference PoC (1.5–3 ч)
**Задачи:**
- Создать структуру репозитория `tariflens`, `pyproject.toml`, `.env.example`, `src/tariflens/config.py`, `tests/test_smoke.py`.
- Подготовить ноутбук `notebooks/01_inference_poc.ipynb`:
  - Автодетект GPU (`T4` / `L4` / `A100`), VRAM, CUDA, PyTorch и автоматический выбор `dtype` (`bfloat16` для L4/A100, `float16` для T4) и безопасного `--max-model-len`.
  - Запуск `vLLM` OpenAI-совместимого сервера с `--enable-prefix-caching` и `--enable-prompt-tokens-details`.
  - Проверка чтения `usage.prompt_tokens_details.cached_tokens` и замера `TTFT` (стриминг) на холодном и прогретом запросе.
  - Пробное извлечение полей в JSON на 1–2 немецких тарифных примерах.

**Критерий готовности:**
- `vLLM` + `Qwen3-4B-Instruct-2507` стабильно стартует в Colab;
- подтверждено ненулевое значение `cached_tokens` при повторном префиксе и измерено ускорение `TTFT`;
- модель корректно понимает немецкие тарифные термины и отдаёт валидный JSON.

### Этап 2. Dataset Generator, Regex Baseline, LLM Extraction & Evidence Tracking (4–6 ч)
**Задачи:**
1. **Полуавтоматический генератор датасета (`datasets/generator/`):**
   - Генерация эталонного `Ground Truth JSON` → рендеринг PDF по **3–4 разным шаблонам вёрстки** (классическая таблица, двухколоночный лист со сносками, текстово-списочный формат).
   - 20–30 синтетических пар `V1/V2`, покрывающих сложные случаи:
     - немецкие десятичные разделители (`32,40 ct/kWh`);
     - цены `brutto` и `netto`;
     - `Grundpreis` в месяц и в год;
     - важные условия в сносках (`*`, `1)`);
     - отсутствующие поля (`not_present`);
     - изменения только в текстовых условиях;
     - одинаковое содержание при изменённой вёрстке (нулевой diff);
     - противоречивые/неоднозначные условия (`ambiguous`).
   - Отдельный отложенный набор из 5–10 реальных публичных немецких `Preisblatt` PDF (`datasets/real_pdfs/`), не используемый при подборе промптов.
2. **Парсинг и Document Cache (`src/tariflens/ingestion/`):**
   - Постраничное извлечение текста и таблиц (`pdfplumber` + fallback).
   - Document Cache по ключу `(sha256(pdf), parser_version)`.
3. **Regex Baseline (`src/tariflens/extraction/regex_extractor.py`):**
   - Простой детерминированный экстрактор без LLM для честного сравнения `Regex vs LLM`.
4. **LLM Extraction + Evidence Tracking (`src/tariflens/extraction/`):**
   - Pydantic-схема с `ExtractedField`: `value`, `unit`, `tax_basis`, `source_page`, `source_text`, `status`.
   - Статусы полей: `verified`, `needs_review`, `not_present`, `ambiguous`, `extraction_failed`.
   - 1 автоматический retry при ошибке валидации Pydantic.
   - Независимый Python-верификатор `verify_evidence()`: нормализует пробелы/переносы, проверяет наличие `source_text` на `source_page` и совпадение числа внутри цитаты; при несовпадении понижает статус до `needs_review`.
5. **Deterministic Diff, Business Rules & Annual Cost Impact (`src/tariflens/pipeline/`):**
   - Вычисление абсолютных и процентных дельт в Python (нормализация `€/Monat` → `€/Jahr`, учёт `netto`/`brutto`).
   - Бизнес-правила риска (рост `Arbeitspreis`/`Grundpreis`, сокращение `Preisgarantie`, удлинение `Mindestvertragsdauer`, статус `needs_review`).
   - Расчёт **Annual Cost Impact** для заданного `Jahresverbrauch` (например, `3.500 kWh`): годовая стоимость до/после, разница в `€` и `%`, флаг `Prüfung erforderlich`.
   - `pytest`-тесты для парсера, regex, evidence verifier, diff и cost impact (работают локально без GPU).

**Критерий готовности:**
- локальные `pytest` зелёные;
- генерируется воспроизводимый датасет с эталонным JSON;
- отчёт сравнения V1/V2 с `Annual Cost Impact` и проверенными цитатами работает end-to-end.

### Этап 3. Evaluation v1 & Storage (`SQLite` + `SQLAlchemy`) (3–5 ч)
**Задачи:**
- Схема `SQLite` через `SQLAlchemy` (`src/tariflens/storage/`): таблицы `documents`, `document_versions`, `extractions`, `comparison_results`, `benchmark_runs`, `inference_metrics`.
- JSONL-логгер технических метрик (`request_id`, `model`, `prompt_version`, `input_tokens`, `cached_tokens`, `output_tokens`, `ttft_ms`, `total_latency_ms`, `tokens_per_second`, `validation_status`, `error_type`, `gpu_memory_mb`).
- Прогон оценки **Regex Baseline vs Qwen3-4B** на синтетическом датасете + независимая проверка на реальных PDF:
  - Field-level Accuracy;
  - Missing Field Detection (`not_present`);
  - устойчивость к разным шаблонам вёрстки;
  - точность определения изменений;
  - бизнес-метрики (доля авто-обработки vs `needs_review`, пропущенные существенные изменения, latency, ориентировочная стоимость 1000 документов).
- Анализ типовых ошибок и фиксация результатов Релиза 1 в `benchmarks/reports/` и `README.md`.

**Критерий готовности Релиза 1:**
- В репозитории есть готовый, протестированный Контур 1 с реальной таблицей `Regex vs LLM`, графиками и анализом ошибок.

---

## 5. RELEASE 2 — RAG Decision Support, Inference Benchmarking & Packaging

**Цель Релиза 2:** добавить второй контур (RAG с фильтрацией метаданных и отказом при отсутствии ответа), провести полный методологически чистый бенчмарк `A–E` + кривую масштабирования контекста, и упаковать проект в FastAPI + Docker.  
**Ориентир по времени:** ~12–16 часов.

### Этап 4. Regulatory & Policy RAG Corpus + Metadata Filtering (4–6 ч)
**Задачи:**
- Собрать корпус базы знаний (`datasets/knowledge_base/`, суммарно ~25–30K токенов — достаточно для масштабирования `4K → 32K`):
  - выдержки из публичных немецких AGB поставщиков, StromGVV / §41 EnWG (`Sonderkündigungsrecht`, сроки уведомления);
  - синтетические внутренние CRM-инструкции по эскалации и уведомлению клиентов.
- Для каждого документа и чанка хранить структурированные метаданные:
  `supplier`, `contract_type`, `document_type`, `valid_from`, `valid_until`, `jurisdiction`, `source_priority`.
- Реализовать `src/tariflens/retrieval/`:
  - индексацию в `FAISS` с `Multilingual E5`;
  - фильтрацию по метаданным до/во время семантического поиска (чтобы не подмешивать AGB чужого поставщика или истёкшие версии);
  - **Retrieval Cache** (инвалидация по версии индекса + учёт фильтров метаданных).
- Подготовить 15–20 проверенных вопросов к базе знаний, включая **3–5 вопросов без ответа в корпусе** для проверки `abstention` (умение отказаться от неподтверждённого вывода).

**Критерий готовности:**
- измерены `Recall@5`, точность ссылок на параграфы и частота корректного отказа (`abstention`) на неразрешимых вопросах;
- фильтрация метаданных покрыта unit-тестами.

### Этап 5. Performance Engineering — Матрица A–E и масштабирование контекста (4–6 ч)
**Задачи:**
- Подготовить `benchmarks/run.py`, `benchmarks/evaluate.py` и ноутбук `notebooks/02_benchmark.ipynb`.
- Прогнать полную **матрицу из 5 конфигураций**:

| Эксперимент | Full Context | RAG | Prefix Cache | Application Cache |
|---|:---:|:---:|:---:|:---:|
| **A** | ✅ | — | — | — |
| **B** | ✅ | — | ✅ | — |
| **C** | — | ✅ | — | — |
| **D** | — | ✅ | ✅ | — |
| **E** | — | ✅ | ✅ | ✅ |

- Проверить **3 сценария нагрузки** для честного сравнения:
  1. Новый документ / холодный кеш, новый вопрос.
  2. Тот же корпус/документ (прогретый префикс), другой вопрос.
  3. Полностью повторяющийся запрос.
- Провести **эксперимент масштабирования контекста** (срез одного корпуса на `4K`, `8K`, `16K`, `32K` токенов — пока позволяет VRAM; OOM фиксировать явно):
  - график `Context Size → TTFT / GPU Memory / Answer Quality`.
- Сохранить все прогоны в `SQLite` и сгенерировать графики (`TTFT`, `P50/P95`, `Tokens/sec`, `Cached Token Ratio`, `Cache Hit Rate`, `GPU Memory`, `Quality`).

**Критерий готовности:**
- все таблицы и графики автоматически сгенерированы из реальных запусков в Colab без придуманных чисел;
- сформулированы честные выводы *«при каких условиях побеждает Full Context + Prefix Cache, при каких RAG, и когда нужен Application Cache»*.

### Этап 6. Packaging — FastAPI, Docker & Portfolio README (3–4 ч)
**Задачи:**
- Тонкий FastAPI-слой (`src/tariflens/api/`):
  - `GET /health`
  - `POST /analyze-diff` (Контур 1: сравнение версий + Evidence Tracking + Annual Cost Impact)
  - `POST /impact` (Контур 2: RAG decision support по изменению)
  - тесты API через `httpx`/`TestClient` (с моком LLM-клиента, без GPU).
- `Dockerfile` для Python-приложения и `docker-compose.yml` (сервис `tariflens-api` + опциональный профиль `vllm` для GPU-хостов).
- Финальный `README.md` (на первом экране: пример отчёта `Annual Cost Impact`, таблица `Regex vs LLM`, графики `A–E` и масштабирования контекста, архитектура, честные ограничения и инструкция воспроизведения).
- Опционально: короткое демо-видео (2–3 мин).

**Критерий готовности Релиза 2:**
- проект запускается локально в Docker и через `pytest` без Colab;
- `README.md` готов для отправки вместе с резюме.
