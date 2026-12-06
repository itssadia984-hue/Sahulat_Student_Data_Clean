# Sahulat Data Clean App — Project Plan

> **Status:** Implemented in v1.0 — see `README.md` for setup and usage.
> **Version:** 1.0 (plan for v1.0 of the app)
> **Prepared for:** Student Data Cleaning Application (Python + OOP + Pandas + Streamlit)

---

## 1. Project Objective

Build a **local-first, Streamlit-based web app** that lets a non-technical user (teacher, school admin, data entry operator) take a messy student dataset (CSV/XLSX), understand how bad it is, fix it safely, verify the result, and download a clean file — while never silently losing or corrupting records.

**One-line pitch:** *Upload → Understand → Clean → Validate → Compare → Export.*

**Success criteria for v1**

| Goal | Measure |
|---|---|
| Usable without Python knowledge | A user completes the full flow using only the UI |
| No silent data loss | Every removed/changed value is visible in a cleaning log; undo available |
| Fast enough | 50,000 rows × 30 columns processed in < 5 s on a normal laptop |
| Safe | Input file is never mutated on disk; all processing in memory |
| Transparent | Before/after metrics and an exportable exception report |

### Non-goals (v1)

- No database, login, or multi-user accounts.
- No cloud storage or external API calls (student data is PII).
- No ML-based record linkage / fuzzy deduplication (v2 candidate).
- No automatic *deletion* of invalid records — validation only flags them.
- No scheduled/batch processing of folders (v2 candidate).

---

## 2. Users & Primary Use Cases

**Personas**

1. **School admin (primary)** — receives exports from different systems, needs one consistent roster.
2. **Teacher** — has a marks sheet with missing marks and inconsistent names.
3. **Data entry operator** — wants to catch typos before submitting.

**Core use cases**

- "I have `students.csv` and want to know if it's usable."
- "Emails are all lowercase/spaced differently; fix them."
- "There are duplicate students; show me and remove them."
- "Which rows have impossible ages or marks > 100?"
- "Give me a clean Excel file plus a list of rows I must fix manually."

---

## 3. Architecture

Layered architecture so that **business logic never lives inside Streamlit callbacks** and can be unit-tested without a browser.

```
┌─────────────────────────────────────────────────────────────┐
│ Presentation (Streamlit)                                    │
│  app.py → ui/pages (Upload, Preview, Profile, Quality,       │
│  Clean, Validate, Export) → ui/components, ui/state         │
└───────────────────────────┬─────────────────────────────────┘
                            │ calls (no pandas logic here)
┌───────────────────────────▼─────────────────────────────────┐
│ Application / Services                                      │
│  CleaningService, ValidationService, ExportService,         │
│  CleaningPipeline, AuditTrail, SessionRepository            │
└───────────────────────────┬─────────────────────────────────┘
                            │
┌───────────────────────────▼─────────────────────────────────┐
│ Domain (pure Python + pandas, UI-agnostic)                  │
│  StudentDataset, DatasetProfile, QualityReport, Issue,      │
│  CleaningStep (ABC) → concrete cleaners,                    │
│  Validator (ABC) → concrete validators, StudentSchema       │
└───────────────────────────┬─────────────────────────────────┘
                            │
┌───────────────────────────▼─────────────────────────────────┐
│ Infrastructure                                              │
│  CsvLoader / ExcelLoader, EncodingDetector,                 │
│  CsvExporter / ExcelExporter, Settings/Config               │
└─────────────────────────────────────────────────────────────┘
```

**Design principles**

1. **Immutable original.** `raw_df` is frozen at upload; every operation produces `working_df` + a log entry. Snapshot stack enables undo.
2. **Report before you fix.** Detection and repair are separate phases, so the user sees the problem before changing anything.
3. **Cleaning ≠ validation.** Cleaning *normalizes* values; validation *flags* records without deleting them.
4. **Config over hard-coding.** Age range, marks range, email policy, duplicate keys, and title-casing rules live in `Settings`/`StudentSchema`.
5. **Every step is explainable.** Each step returns rows/values affected and a human-readable summary.
6. **Streamlit is disposable.** Delete the UI tomorrow and the domain layer still works and passes tests.

---

## 4. OOP Class Model

### 4.1 Domain entities

| Class | Responsibility | Key collaborators |
|---|---|---|
| `Settings` | Global config: max file size, allowed extensions, encoding fallbacks, quality-score weights. Loaded from env/defaults. | — |
| `ColumnSpec` | Expected column: canonical name, aliases, dtype, required?, min/max, allowed values, missing-value policy. | `StudentSchema` |
| `StudentSchema` | Registry of `ColumnSpec`s + header-mapping rules. Answers "does this uploaded frame look like student data?" | `ColumnSpec`, `HeaderMapper` |
| `StudentDataset` | Owns `raw_df`, `working_df`, source metadata (filename, sheet, encoding, upload time), and a snapshot stack. All mutations go through it. | `DataFrame` |
| `DatasetProfile` | Immutable snapshot of facts: row/column count, dtypes, per-column missing counts, duplicate count, memory usage, sample rows. | `Profiler` |
| `ColumnProfile` | Per-column facts: dtype, null %, unique count, min/max/mean (numeric), top values, whitespace-issue count. | `Profiler` |
| `Issue` | Dataclass: `id`, `category` (missing/duplicate/format/validation), `severity` (info/warning/error), `column`, `row_indices`, `message`, `suggested_action`, `auto_fixable`. | `QualityReport` |
| `QualityReport` | Collection of `Issue`s + overall **quality score** + counts per category. Serializable for export. | `Issue`, `QualityScorer` |
| `CleaningAction` | Dataclass: step name, parameters, rows affected, cells changed, timestamp, before/after metric delta. | `AuditTrail` |
| `AuditTrail` | Ordered list of `CleaningAction`s + snapshot references. Supports undo/redo and "download log". | `StudentDataset` |

### 4.2 Loading & export (Strategy + Factory)

| Class | Responsibility |
|---|---|
| `BaseLoader` (ABC) | `load(file) -> StudentDataset`; validates extension/size; raises typed `LoadError`. |
| `CsvLoader` | Delimiter sniffing, encoding detection (`utf-8-sig` → `utf-8` → `cp1252` → `latin-1`), header detection, `dtype=str` first pass to avoid silent coercion. |
| `ExcelLoader` | `openpyxl` engine, sheet listing/selection, reads all cells as objects, detects merged/empty headers, strips `Unnamed:` columns. |
| `LoaderFactory` | Chooses loader from extension; single entry point for the UI. |
| `BaseExporter` (ABC) | `export(dataset, options) -> bytes`. |
| `CsvExporter` | UTF-8 with BOM (`utf-8-sig`) so Excel opens it correctly; configurable delimiter. |
| `ExcelExporter` | Multi-sheet workbook: `Clean_Data`, `Invalid_Records`, `Cleaning_Log`, `Summary`. Column widths, frozen header, autofilter. |

### 4.3 Cleaning (Template Method / Pipeline + Strategy)

| Class | Responsibility |
|---|---|
| `CleaningStep` (ABC) | `name`, `description`, `is_applicable(dataset)`, `preview(dataset) -> ImpactEstimate`, `apply(dataset) -> CleaningAction`. |
| `DropEmptyRowsColumns` | Remove fully empty rows/columns (opt-in). |
| `WhitespaceCleaner` | Trim, collapse internal spaces, strip NBSP/zero-width/invisible chars, tabs, newlines. |
| `TextCaseNormalizer` | Lowercase emails; Title Case names; canonical mapping for categorical values (gender, class, section). |
| `NameStandardizer` | Title case with exceptions (Mc/Mac, O'Brien, hyphenated, initials), remove honorifics, digits/symbols, duplicate spaces. |
| `TypeCoercer` | Age → nullable Int, marks → nullable Float, dates → datetime, IDs → string (never numeric). Records coercion failures as issues. |
| `MissingValueHandler` | Per-column strategy: `leave`, `drop_rows`, `fill_constant`, `fill_mean/median` (numeric), `fill_mode` (categorical). Preview impact before applying. |
| `DuplicateHandler` | Exact duplicates or key-based (`student_id`, or `name + email`); keep first/last; compare on normalized values. |
| `CategoryMapper` | Dictionary-driven standardization ("M", "male", "MALE" → "Male"); unknown values flagged, never guessed. |
| `CleaningPipeline` | Ordered list of steps; runs only enabled steps; supports dry-run, per-step preview, undo via snapshots; aggregates the audit trail. |

**Pipeline order (important — affects correctness)**

```
1. Header normalization + column mapping     (aliases → canonical names)
2. Structural cleanup                        (drop empty rows/cols, dedupe headers)
3. Text normalization                        (whitespace → case → categories)
4. Name standardization                      (after whitespace, before dedupe)
5. Type coercion                             (age/marks/date/ID)
6. Duplicate detection & removal             (on normalized values)
7. Missing-value handling                    (counts change here, so near the end)
8. Validation pass (non-destructive)         (flags only)
9. Re-profile + quality score + export
```

*Rationale:* duplicates must be detected **after** whitespace/case cleanup, otherwise `"Ali "` and `"Ali"` slip through. Row-dropping must happen **after** dedupe so "rows affected" numbers are honest. Validation runs **after** cleaning so only genuine problems are flagged.

### 4.4 Validation (Strategy + Composite)

| Class | Responsibility |
|---|---|
| `BaseValidator` (ABC) | `column`, `severity`, `validate(series) -> ValidationResult` (mask of failing rows + reason codes + messages). |
| `RequiredFieldValidator` | Non-null, non-blank for `student_id`, `name`, `email`. |
| `EmailValidator` | Structural regex + hard rules: exactly one `@`, domain contains `.`, no spaces, TLD ≥ 2, length limits, no leading/trailing dot, no consecutive dots. Optional typo suggestions (`gmial.com` → `gmail.com`) and disposable-domain flag. |
| `AgeValidator` | Coercible to integer, within configurable range (default **5–100**, flags non-numeric, negative, decimal). |
| `MarksValidator` | Numeric, within `0..max_marks` (default 100, per-column configurable), flags text, negative, out-of-range. |
| `StudentIdValidator` | Non-empty, unique (duplicate IDs are errors), configurable pattern. |
| `DuplicateEmailValidator` | Flags emails used by more than one student (warning). |
| `ValidationEngine` | Runs all enabled validators, merges results into a per-row **issue matrix**, produces `QualityReport` + "invalid records" view. Never mutates data. |

### 4.5 Application services

| Class | Responsibility |
|---|---|
| `CleaningService` | Builds the pipeline from UI choices, executes dry-run/apply, updates the audit trail. |
| `ValidationService` | Runs `ValidationEngine`, annotates a copy with `_validation_status` / `_validation_notes` for display only. |
| `ProfileService` | Produces `DatasetProfile` before and after (for comparison). |
| `ExportService` | Assembles workbook/CSV bytes + summary + invalid records + log. |
| `SessionRepository` | Thin wrapper over `st.session_state`: owns the dataset, pipeline config, and cached profiles. Keeps the UI stateless. |

---

## 5. Feature Plan (traceable to the brief)

Legend: **Detect** = read-only analysis, **Fix** = mutation, **Flag** = validation only.

| # | Feature | Module | Behavior / Rules | Acceptance criteria |
|---|---|---|---|---|
| F1 | Upload CSV/Excel | `io/loaders.py` | CSV + `.xlsx`/`.xlsm`; size cap (default 200 MB, configurable); drag-and-drop; sheet picker for multi-sheet workbooks; encoding fallback; delimiter sniffing | File loads or a human-readable error is shown; original file untouched |
| F2 | Display dataset | `ui/pages/preview` | Scrollable `st.dataframe`, page size control, column selector, search box; show "showing X of Y rows" | User can inspect data without freezing the browser |
| F3 | Dataset info | `Profiler` | Rows, columns, dtypes, column names, null counts, memory usage, numeric summaries | Matches `df.info()` numbers; shown in a table |
| F4 | Detect missing values | `Profiler` + `MissingValueHandler.preview` | Count + % per column; heatmap (optional); list rows with nulls in required fields | Every null is attributable to a column |
| F5 | Handle missing values | `MissingValueHandler` | Per-column strategy selection; preview shows rows/cells affected; undo available; never fills required ID/name silently | User sees exactly what will change before applying |
| F6 | Detect duplicates | `DuplicateHandler.preview` | Exact duplicates + key-based (`student_id`, `name+email`) on normalized values; show duplicate groups | Groups displayed with the rows that would be kept/removed |
| F7 | Remove duplicates | `DuplicateHandler` | Keep first/last; explicit confirmation; logged with row indices | Before/after row counts reconcile exactly |
| F8 | Detect inconsistent text formatting | `WhitespaceCleaner.preview`, `CategoryMapper` | Detects leading/trailing/multiple spaces, non-breaking spaces, mixed case categories, honorifics in names | Count of affected cells shown per column |
| F9 | Clean extra spaces | `WhitespaceCleaner` | `str.strip`, collapse `\s+`, remove `\u00A0`, `\u200B`, tabs/newlines | No value differs only by whitespace after cleaning |
| F10 | Standardize names | `NameStandardizer` | Title case with exceptions, remove `Mr./Ms./Dr.`, digits, stray punctuation, collapse spaces; preserve `O'Brien`, `McDonald`, hyphenated, initials | "  ali  raza " → "Ali Raza"; exceptions verified by tests |
| F11 | Validate emails | `EmailValidator` | Structural + policy rules; invalid flagged with reason; optional lowercase/trim auto-fix; duplicate-email warning; domain typo suggestion | Valid/invalid counts shown; invalid rows listed, not deleted |
| F12 | Validate age & marks | `AgeValidator`, `MarksValidator` | Age integer in range; marks numeric in range; per-column max for marks | Out-of-range/non-numeric rows flagged with reason |
| F13 | Identify invalid records | `ValidationEngine` | Union of all hard failures → row-level status + reasons; filter view; downloadable exception report | Every invalid row has ≥ 1 human-readable reason |
| F14 | Before/after comparison | `ProfileService` | Metric table (rows, cols, missing cells, duplicates, invalid emails/ages/marks, whitespace issues, quality score) + side-by-side sample + cleaning log | Deltas reconcile with the audit trail |
| F15 | Download cleaned file | `ExportService` | CSV (utf-8-sig) and XLSX with `Clean_Data`, `Invalid_Records`, `Cleaning_Log`, `Summary` sheets; filename stamped | File opens in Excel with correct encoding and sheets |

> Note: the brief's item 14 was cut off ("Display before …"). Interpreted as **before/after comparison**; item 15 (download) is a stated objective, so it is included. See §14 for confirmation.

---

## 6. Quality Report & Score

**Report structure**

- Summary cards: rows, columns, missing cells, duplicate rows, invalid records, quality score.
- Tabs/sections by category: Schema, Missing, Duplicates, Formatting, Validation.
- Issue table columns: `id`, `severity`, `category`, `column`, `affected_rows`, `message`, `suggested_action`, `auto_fixable`.

**Score (0–100, configurable weights)** — start at 100, subtract:

| Problem | Weight | Cap |
|---|---|---|
| Missing cells (ratio) | 25 | 25 |
| Duplicate rows (ratio) | 20 | 20 |
| Invalid emails (ratio) | 15 | 15 |
| Invalid ages / marks (ratio) | 10 + 10 | 20 |
| Formatting issues (ratio) | 10 | 10 |
| Schema problems (unmapped/required columns) | 10 | 10 |

Clamp to `[0, 100]`, show one decimal. Score is advisory, never a gate.

---

## 7. Streamlit UI Plan

**v1: single page, 6 tabs** (simplest mental model, no routing bugs; multipage can come later).

```
┌──────────────────────────────────────────────────────────────┐
│  🧹 Sahulat Data Clean App                    [Settings ⚙]   │
│  Upload → Understand → Clean → Validate → Export             │
├──────────────────────────────────────────────────────────────┤
│ 1 Upload │ 2 Preview │ 3 Profile │ 4 Quality │ 5 Clean │ 6 Export │
├──────────────────────────────────────────────────────────────┤
│  [ Upload CSV/XLSX ]      Sheet: [▼]   Encoding: [auto]      │
│  ┌────────────────────────────────────────────────────────┐  │
│  │ preview table (first 100 rows)                         │  │
│  └────────────────────────────────────────────────────────┘  │
│  Rows 1,204 · Columns 14 · Missing 87 · Dupes 12 · Score 68  │
│  [ Run cleaning ]  [ Validate ]  [ Undo last step ]          │
└──────────────────────────────────────────────────────────────┘
```

| Tab | Contents |
|---|---|
| **1 Upload** | File uploader, sheet selector, encoding override, size/type validation, "use sample dataset" button |
| **2 Preview** | `st.dataframe`, row-count selector, column filter, search |
| **3 Profile** | KPI cards, dtype table, per-column missing table, numeric describe, value counts for categoricals |
| **4 Quality** | Score gauge + issue table with severity filter; "why?" expanders |
| **5 Clean** | Step list with toggles + per-step **Preview impact**; column-mapping table; missing-value strategy editor; duplicate key selector; "Apply selected steps" + progress bar |
| **6 Export** | Before/after metric table, side-by-side sample, cleaning log, invalid-records table, download CSV/XLSX buttons |

**UX rules**

- Destructive actions (drop rows, overwrite values) require an explicit confirm checkbox.
- Every action shows a toast + appears in the log.
- Empty states explain the next step ("Upload a file to begin").
- Long operations: `st.status`/progress bar; never block silently.
- Errors: plain-language message + "What to try" hint; details in an expander.

**State management**

- `st.session_state` holds: `dataset` (raw + working), `pipeline_config`, `profile_cache`, `audit_trail`, `validation_report`.
- `@st.cache_data` keyed by file **hash** for load + profile, so reruns (widgets) stay fast.
- A single `SessionRepository` object mediates access; UI components never touch DataFrames directly.
- Guard against Streamlit rerun traps: no mutation inside render functions, only in button callbacks.

---

## 8. Data Model & Internal Contracts

**Canonical student columns** (configurable via `StudentSchema`; aliases mapped on upload):

| Canonical | Type | Required | Rules |
|---|---|---|---|
| `student_id` | string | yes | unique, non-blank |
| `name` | string | yes | non-blank, standardized |
| `email` | string | yes | valid email, unique (warning) |
| `age` | Int64 (nullable) | no | 5–100 |
| `class` / `grade` | category | no | canonical set |
| `section` | category | no | canonical set |
| `marks` / subject marks | Float64 | no | 0–100 (per column) |
| `gender` | category | no | Male/Female/Other/blank |
| `phone` | string | no | digits, length 10–15 |
| `dob` | datetime | no | not in future; consistent with age if both present |
| `attendance_%` | Float64 | no | 0–100 |

Unmapped extra columns are **preserved** and shown with a warning — never dropped automatically.

**Per-row validation annotation** (display only, not exported into clean data):

`_valid` (bool), `_issue_count` (int), `_issue_codes` (list/str), `_issue_messages` (str).

**Cleaning log row:** `step`, `column`, `action`, `rows_affected`, `cells_changed`, `parameters`, `timestamp`, `summary`.

---

## 9. Error Handling & Edge Cases

| Situation | Planned behavior |
|---|---|
| Empty file / no rows | Friendly error, no crash |
| No header row / duplicate headers | Detect, show mapping UI, de-duplicate header names (`name`, `name_2`) |
| Unsupported extension | Reject with allowed list |
| Wrong encoding | Try fallbacks; if still broken, let user pick encoding; show replacement-char count |
| Password-protected XLSX | Clear message: "remove protection and re-upload" |
| Multi-sheet workbook | Sheet selector; default first non-empty sheet |
| Numbers stored as text / commas in numbers | Coerce with logging; flag unparseable |
| Excel serial dates | Convert via `openpyxl` handling; flag ambiguous |
| Fully empty rows/columns | Detected, optional removal, logged |
| Formulas / merged cells | Formula → cached value where available; merged headers flattened, flagged |
| Huge file | Size guard, row cap warning, `st.progress`, chunked reading if needed (v1.1) |
| All values invalid in a column | No auto-fill; report only |
| Upload replaced mid-session | Confirm reset, clear state and audit trail |
| Streamlit rerun during long op | Work in callbacks, cache results, disable button while running |

---

## 10. Performance & Privacy

- Load CSVs with `dtype=str` + low-memory chunks where possible; convert only mapped columns.
- Cache load/profile by SHA-256 of file bytes.
- Avoid `df.apply` row-wise on large frames; use vectorized string ops (`str.strip`, `str.replace`, `str.title`), `factorize`, `duplicated`.
- Cap preview rendering (`st.dataframe` first N rows) — never render 100k rows.
- Everything in memory; no telemetry, no external calls, no disk writes except the user's explicit download.
- README privacy note: student data is PII; deploy on a trusted machine; optionally disable sample data containing real names.

---

## 11. Project Structure

```
sahulat-data-clean-app/
├── app.py                      # thin Streamlit entrypoint
├── pyproject.toml              # deps + tooling (ruff, black, mypy, pytest)
├── requirements.txt
├── README.md
├── PROJECT_PLAN.md
├── .streamlit/config.toml      # theme, server limits
├── src/sahulat/
│   ├── __init__.py
│   ├── config.py               # Settings defaults
│   ├── schema.py               # ColumnSpec, StudentSchema, header aliases
│   ├── errors.py               # LoadError, CleaningError, ValidationError
│   ├── io/
│   │   ├── encoding.py
│   │   ├── loaders.py
│   │   └── exporters.py
│   ├── core/
│   │   ├── dataset.py
│   │   ├── profiler.py
│   │   ├── issues.py
│   │   ├── quality.py
│   │   └── audit.py
│   ├── cleaning/
│   │   ├── base.py
│   │   ├── structural.py
│   │   ├── text.py
│   │   ├── names.py
│   │   ├── types.py
│   │   ├── missing.py
│   │   ├── duplicates.py
│   │   └── pipeline.py
│   ├── validation/
│   │   ├── base.py
│   │   ├── email.py
│   │   ├── age.py
│   │   ├── marks.py
│   │   ├── required.py
│   │   └── engine.py
│   ├── services/
│   │   ├── cleaning_service.py
│   │   ├── validation_service.py
│   │   ├── profile_service.py
│   │   └── export_service.py
│   └── ui/
│       ├── state.py            # SessionRepository
│       ├── components.py       # KPI cards, issue table, step cards
│       ├── theme.py
│       └── tabs/
│           ├── upload.py
│           ├── preview.py
│           ├── profile.py
│           ├── quality.py
│           ├── clean.py
│           └── export.py
└── tests/
    ├── fixtures/               # messy CSVs/XLSX + expected outputs
    ├── unit/                   # per cleaner/validator
    ├── integration/            # pipeline end-to-end
    └── ui/                     # streamlit AppTest smoke tests
```

---

## 12. Dependencies

| Package | Purpose |
|---|---|
| `streamlit` | UI |
| `pandas` | DataFrames |
| `numpy` | Nullable dtypes, numeric ops |
| `openpyxl` | XLSX read/write |
| `python-dateutil` | Date parsing (optional, v1.1) |
| `pytest`, `pytest-cov` | Tests |
| `ruff`, `black`, `mypy` | Lint/format/type-check |
| `streamlit.testing.v1.AppTest` | UI smoke tests |

Pin versions in `pyproject.toml`; target Python **3.10+** (3.11/3.12 recommended).

---

## 13. Testing Strategy

1. **Unit tests per cleaner** — table-driven cases: `"  ali  raza "` → `"Ali Raza"`; `"o'brien"` → `"O'Brien"`; NBSP removal; duplicate detection after normalization; marks `"85 "`.
2. **Validator tests** — valid/invalid email corpus (edge: `a@b`, `a@@b`, `a@b..com`, unicode domains), age boundaries (4/5/100/101, `"12.5"`, `"abc"`), marks 0/100/101/`-1`.
3. **Pipeline integration** — fixed messy fixture → assert exact row/cell deltas, audit trail length, no mutation of `raw_df`.
4. **Invariant tests** — row count after "no-op" cleaning is unchanged; every dropped row appears in the log; clean file round-trips through loader.
5. **UI smoke tests** — `AppTest`: upload → tabs render → clean → download; assert no exceptions.
6. **Property-based (v1.1)** — Hypothesis for idempotency: cleaning twice = cleaning once.

**Definition of done for a cleaner:** typed, docstring, unit tests (happy + edge), logged, dry-run preview, undo tested.

---

## 14. Delivery Roadmap

| Phase | Scope | Deliverable | Est. |
|---|---|---|---|
| **0. Plan** | This document + decisions confirmed | Approved plan | ✅ |
| **1. Skeleton + Upload** | Project setup, settings, schema, loaders, `app.py`, Upload + Preview tabs, sample dataset | App boots, loads CSV/XLSX | 1–2 days |
| **2. Profiling + Quality** | `Profiler`, `Issue`, `QualityReport`, Profile + Quality tabs (missing/dupes/format detection) | Full read-only diagnosis | 2 days |
| **3. Cleaning engine** | `CleaningStep` framework, whitespace/name/case/type cleaners, pipeline, audit + undo, Clean tab | User can fix data safely | 2–3 days |
| **4. Missing + duplicates** | Fill/drop strategies, dedupe keys, previews, confirmations | Complete cleaning toolkit | 1–2 days |
| **5. Validation** | Email/age/marks/required validators, invalid-records view | Exception report | 1–2 days |
| **6. Compare + Export** | Before/after metrics, CSV/XLSX exporter with 4 sheets | Downloadable clean file | 1 day |
| **7. Hardening** | Tests, edge cases, performance pass, README, demo data, deploy notes | v1.0 release | 2 days |

**Milestone demo at end of Phase 2:** upload a deliberately messy file and see every issue listed — this is the "wow" moment and validates the architecture early.

**v1.1 candidates:** column-mapping UI for arbitrary headers, manual cell editing (`st.data_editor`), fuzzy name matching, per-subject marks, saved cleaning templates, batch folder mode, PDF summary.

---

## 15. Decisions Needed (defaults proposed)

| # | Question | Proposed default |
|---|---|---|
| 1 | Expected columns / marks scale? | `student_id, name, email, age, class, section, marks, gender, phone`; marks 0–100 |
| 2 | Valid age range for "student"? | 5–100 (configurable) |
| 3 | Should cleaning ever delete rows? | Only duplicates + explicit user choice; missing values default to "leave/flag" |
| 4 | Duplicate identity key? | `student_id` if present, else `name + email` |
| 5 | Should invalid emails/ages/marks be auto-corrected? | No — flag only; auto-fix limited to trim/lowercase |
| 6 | Output formats? | CSV (`utf-8-sig`) + XLSX (4 sheets) |
| 7 | Max upload size? | 200 MB / 100k rows warning |
| 8 | Single page (tabs) or multipage? | Single page, 6 tabs for v1 |
| 9 | Language of UI? | English (Urdu labels as v1.1 option) |
| 10 | Deployment? | Local `streamlit run app.py`; Docker in v1.1 |

---

## 16. Risks & Mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| Silent data loss | High | Immutable raw copy, audit trail, undo, confirmations, tests asserting row deltas |
| Over-aggressive name "fixes" | High | Conservative Title Case, exception dictionary, preview, no ML guessing |
| Incorrect email validation (false negatives) | Medium | Regex + structural rules + tests; never delete, only flag |
| Ambiguous/unknown headers | Medium | Alias mapping + mapping UI + "preserve unmapped columns" rule |
| Large file freezes UI | Medium | Size guard, cached load, vectorized ops, progress, preview caps |
| Streamlit rerun/state bugs | Medium | `SessionRepository`, callbacks only, AppTest coverage |
| Scope creep (fuzzy matching, auth) | Medium | Explicit non-goals + v1.1 backlog |
| PII exposure | High | Local processing, no telemetry, privacy note, no raw data in logs |

---

## 17. Next Step

1. Confirm the defaults in §15 (or edit them).
2. Approve this plan.
3. Start **Phase 1**: project scaffold, `Settings`/`StudentSchema`, loaders, and the Upload/Preview tabs — no cleaning logic yet.
