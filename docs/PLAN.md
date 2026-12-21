# TarifLens — Развёрнутый план проекта (Release 1 & Release 2)

**Название:** `TarifLens — Benchmarking Small Language Models for Energy Tariff Document Intelligence`  
**Позиционирование:** *Evidence-based document intelligence & regulatory decision support pipeline for Austrian electricity tariffs, combining structured LLM extraction, deterministic verification/business rules, RAG with metadata filtering, and GPU inference optimization.*

---

## 1. Цели и ключевые принципы

Проект решает реальную бизнес-задачу австрийского энергорынка (аналог мониторинга `Preisblatt` / `Tarifblatt` в CRM): при выходе новой версии тарифного документа система автоматически извлекает условия, проверяет их достоверность по первоисточнику, детерминированно вычисляет финансовые изменения и риски (включая **20 % USt**, `Gratismonate` и `Wechselbonus`), подтягивает релевантные положения из нормативной базы (**AGB / ElWOG 2010 / E-Control / внутренние инструкции**) и готовит отчёт для подтверждения человеком (**Human-in-the-loop**).

**Инженерный принцип (Tech-Scouting):**
Мы не доказываем заранее, что «LLM или RAG всегда лучше». Мы экспериментально измеряем:
- где регулярные выражения (`Regex`) справляются лучше или хуже малой LLM (`Qwen3-4B`);
- где `Full Context + Prefix Caching` выигрывает или проигрывает у `RAG`;
- при каком размере контекста `Full Context` упирается в VRAM / латентность;
- как три уровня кеширования влияют на `TTFT`, `P50/P95` и долю повторно использованных токенов.

### Жёсткие ограничения скоупа (что сознательно НЕ делаем)
- Без LangChain / LangGraph и без автономных ReAct-агентов (управляемый пайплайн с вероятностным извлечением и детерминированной валидацией/арифметикой).
- Одна модель: `Qwen/Qwen3-4B-Instruct-2507`.
- Один бизнес-процесс (австрийские тарифы электроэнергии `Preisblatt` / `Tarifblatt` + AGB/инструкции, **20 % USt**).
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
[Корпус: AGB, ElWOG 2010 (§ 80 / § 76), E-Control, внутренние CRM-инструкции]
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

### Этап 1. Feasibility & Colab Inference PoC (1.5–3 ч) — ✅ ВЫПОЛНЕНО
**Задачи:**
- Создать структуру репозитория `tariflens`, `pyproject.toml`, `.env.example`, `src/tariflens/config.py`, `tests/test_smoke.py`.
- Подготовить ноутбук `notebooks/01_inference_poc.ipynb`:
  - Автодетект GPU (`T4` / `L4` / `A100`), VRAM, CUDA, PyTorch и автоматический выбор `dtype` (`bfloat16` для L4/A100, `float16` для T4) и безопасного `--max-model-len`.
  - Запуск `vLLM` OpenAI-совместимого сервера с `--enable-prefix-caching` и `--enable-prompt-tokens-details`.
  - Проверка чтения `usage.prompt_tokens_details.cached_tokens` и замера `TTFT` (стриминг) на холодном и прогретом запросе.
  - Пробное извлечение полей в JSON на немецкоязычном тарифном примере.

**Фактические результаты прогона (Colab `NVIDIA L4`, 22.0 GB VRAM, `bfloat16`, `CUDA 13.0`):**
- `vLLM` + `Qwen/Qwen3-4B-Instruct-2507` стартовал за **240.1 сек** (включая скачивание весов и прогрев GPU); оба флага `--enable-prefix-caching` и `--enable-prompt-tokens-details` приняты без ошибок.
- Prefix Caching (`5 340` → `5 345` токенов промпта):
  - `COLD`: `cached_tokens = 0` (`0.0%`), `TTFT = 985.4 ms`, `28.8 tok/s`
  - `WARM`: `cached_tokens = 5 312` (`99.4%`), `TTFT = 81.5 ms`, `28.1 tok/s` → **ускорение `TTFT` в `12.09×`**.
- JSON-извлечение + Python-проверка цитат: валидный JSON без обёртки, **5/5 полей** с `quote_in_doc=True` (`TTFT = 85.0 ms`, `30.1 tok/s`).

### Этап 2. Dataset Generator, Regex Baseline, LLM Extraction & Evidence Tracking (4–6 ч) — ✅ ВЫПОЛНЕНО
**Задачи:**
1. **Полуавтоматический генератор датасета (`datasets/generator/`):**
   - Генерация эталонного `Ground Truth JSON` → рендеринг PDF по **4 разным шаблонам вёрстки** (классическая таблица, двухколоночный лист со сносками, текстово-списочный формат, двухстраничная карточка).
   - 24 синтетические австрийские пары `V1/V2` (4-значные PLZ, оговорка *exkl. Netzentgelte, Steuern und Abgaben*, `20 % USt`), покрывающие сложные случаи:
     - немецкие десятичные разделители (`16,80 ct/kWh`);
     - цены `brutto` и `netto` (AT **20 % USt**);
     - `Grundpreis` / `Grundpauschale` в месяц и в год;
     - важные условия в сносках (`*`, `1)`);
     - отсутствующие поля (`not_present`);
     - изменения только в текстовых условиях (`Fixpreis` → `Float / ÖSPI`, `Bindungsfrist`);
     - появление/отмена `Gratismonate` и `Neukundenbonus` / `Wechselbonus`;
     - одинаковое содержание при изменённой вёрстке (нулевой diff);
     - противоречивые/неоднозначные условия (`ambiguous`).
   - Отдельный отложенный набор из 5–10 реальных публичных австрийских `Preisblatt` PDF (`datasets/real_pdfs/`), не используемый при подборе промптов (добавляется позже).
2. **Парсинг и Document Cache (`src/tariflens/ingestion/`):**
   - Постраничное извлечение текста и таблиц (`pdfplumber` + fallback на PyMuPDF).
   - Document Cache по ключу `(sha256(pdf), parser_version)`.
3. **Regex Baseline (`src/tariflens/extraction/regex_extractor.py`):**
   - Простой детерминированный экстрактор без LLM для честного сравнения `Regex vs LLM`.
4. **LLM Extraction + Evidence Tracking (`src/tariflens/extraction/`):**
   - Pydantic-схема с `ExtractedField`: `value`, `unit`, `tax_basis`, `source_page`, `source_text`, `status`, `verification_note`.
   - 7 полей тарифа: `arbeitspreis`, `grundpreis`, `preisgarantie_monate`, `mindestvertragsdauer_monate`, `neukundenbonus`, `gratismonate`, `kuendigungsfrist_wochen`.
   - Статусы полей: `verified`, `needs_review`, `not_present`, `ambiguous`, `extraction_failed`.
   - 1 автоматический retry при ошибке валидации Pydantic.
   - Независимый Python-верификатор `verify_extraction()`: нормализует пробелы/переносы, проверяет наличие `source_text` на `source_page`, совпадение числа внутри цитаты и отсутствие конфликта `tax_basis`; при несовпадении понижает статус до `needs_review`.
5. **Deterministic Diff, Business Rules & Annual Cost Impact (`src/tariflens/pipeline/`):**
   - Вычисление абсолютных и процентных дельт в Python (нормализация `€/Monat` → `€/Jahr`, учёт `netto`/`brutto` с **20 % USt**).
   - Бизнес-правила риска (рост `Arbeitspreis`/`Grundpreis`, сокращение/отмена `Preisgarantie`, удлинение `Bindungsfrist` / предупреждение при > 12 мес., сокращение бонусов/`Gratismonate`, переход на `Float`/`ÖSPI`, статус `needs_review`).
   - Расчёт **Annual Cost Impact** для заданного `Jahresverbrauch` (например, `3.500 kWh`): годовая стоимость 1-го года (с `Gratismonate` и `Neukundenbonus`) и повторяющихся лет (`recurring`), разница в `€` и `%`, флаг `Prüfung erforderlich`.
   - `pytest`-тесты для генератора, парсера, regex, evidence verifier, LLM-клиента (с моком), diff и cost impact (работают локально без GPU).

**Критерий готовности:**
- локальные `pytest` зелёные;
- генерируется воспроизводимый датасет с эталонным JSON;
- отчёт сравнения V1/V2 с `Annual Cost Impact` и проверенными цитатами работает end-to-end.

### Этап 3. Evaluation v1 & Storage (`SQLite` + `SQLAlchemy`) (3–5 ч) — ✅ ВЫПОЛНЕНО
**Фактические результаты прогона (Colab `NVIDIA L4`, `22 GB VRAM`, `bfloat16`, `vLLM`):**
- `synthetic_at_v1` (24 пары / 48 PDF / 336 полей, [contour1_report.md](../benchmarks/reports/contour1_report.md)): `Regex` **100.0%** vs `Qwen3-4B` **99.1%** (`333/336`), `not_present` F1 **100.0%**, `cached_token_ratio` **66.9%**.
- Holdout `real_at_holdout_v1` (9 реальных австрийских PDF / 6 поставщиков / 63 поля, [real_pdfs_report.md](../benchmarks/reports/real_pdfs_report.md)): `Qwen3-4B` **87.3%** Value Accuracy vs `Regex` **47.6%** (`+39.7 pp`), Strict Accuracy **61.9%** vs **47.6%**, `ambiguous` **2/3** vs **0/3**, `extraction_failed` **0.0%**.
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

### Этап 4. Regulatory & Policy RAG Corpus + Metadata Filtering (4–6 ч) — ✅ ВЫПОЛНЕНО
**Фактические результаты (`intfloat/multilingual-e5-small`):**
- Корпус `datasets/knowledge_base/`: **10 документов | 19 218 слов | ~27 866 токенов | 111 чанков**.
- `Recall@3 / Recall@5`: **100.0% / 100.0%**, `MRR@5`: **1.000**, `Section Citation Hit@5`: **100.0%**.
- `Metadata Leak Count`: **0**; `Abstention Accuracy` (`min_score=0.85`): **100.0%** (`0%` ложных отказов).
- Задержка: `18.146 мс` (cold) → `0.025 мс` (`Retrieval Cache`).
**Задачи:**
- Собрать корпус базы знаний (`datasets/knowledge_base/`, суммарно ~25–30K токенов — достаточно для масштабирования `4K → 32K`):
  - выдержки из публичных австрийских AGB поставщиков (Wien Energie, Verbund, EVN, Energie Steiermark, KELAG и др.), **ElWOG 2010 (§ 80 / § 76)**, правила **E-Control** (`Widerspruchsrecht`, сроки уведомления);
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

### Этап 5. Performance Engineering — Матрица A–E и масштабирование контекста (4–6 ч) — ✅ ВЫПОЛНЕНО
**Фактические результаты прогона (Colab `NVIDIA L4`, `22 GB VRAM`, `max_model_len=24,576`, [ae_report.md](../benchmarks/reports/ae_report.md)):**
- **B (`Full Context + Prefix Cache`, `~17.4K` токенов):** `99.7%` KV cache hit и ускорение `TTFT` в **`37.3×`** (`4,339.9 → 116.3 ms`) на повторных вопросах к тому же корпусу.
- **C/D (`RAG`, `1.6K–2.8K` токенов):** снижение промпт-токенов в **6–10×** и ускорение `TTFT` в **`8.6–14.4×`** на холодных документах (`298–542 ms` vs `4,285–4,638 ms`).
- **E (`RAG + Prefix + App Cache`):** повторный идентичный запрос отдаётся за **`0.1 ms`** (`0` LLM-токенов).
- Масштабирование `4K → 32K`: `7,011` токенов (`1,341.9 ms`), `13,898` токенов (`3,206.0 ms`); цели `16K` (`~27.8K` факт.) и `32K` → `oom_or_context_limit`.
**Задачи:**
- Подготовить `benchmarks/run_ae.py`, `benchmarks/plot_ae.py` и ноутбук `notebooks/03_benchmark_ae_colab.ipynb`.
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

### Этап 6. Packaging — FastAPI, Docker & Portfolio README (3–4 ч) — ✅ ВЫПОЛНЕНО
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
