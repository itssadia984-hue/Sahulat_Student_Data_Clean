<<<<<<< HEAD
# 🧹 Sahulat Data Clean App

A complete, beginner-friendly **student data cleaning studio** built with Python, object-oriented programming, Pandas and Streamlit.

Upload a messy roster, understand every problem, clean it safely, validate the result, compare before/after, and download a file you can trust. **The original upload is never modified.**

---

## ✨ What it does

| Step | What you get |
| --- | --- |
| **1. Upload** | CSV, XLSX and XLSM support, automatic encoding/delimiter detection, Excel sheet switching, leading zeros preserved (`001` stays `001`). |
| **2. Analyse** | Rows, columns, data types, missing values, exact duplicates and whitespace issues — all before changing anything. |
| **3. Clean** | Trim spaces, standardise names/emails/categories, remove duplicates on a chosen key, fill or drop missing values. Every action is logged and can be undone. |
| **4. Validate** | Flag invalid emails, ages, marks and missing required fields. Invalid rows are **reported, never deleted**. |
| **5. Compare** | Original vs cleaned metrics, quality score, side-by-side row previews and the full cleaning log. |
| **6. Export** | Clean CSV, or a formatted four-sheet Excel workbook (`Clean_Data`, `Invalid_Records`, `Cleaning_Log`, `Summary`). |

Everything runs locally in memory. No file is written to disk and no external service is called.

---

## 🚀 Quick start

Requires **Python 3.10+** (tested with 3.14, Pandas 3, Streamlit 1.58).

```powershell
# 1. Create and activate a virtual environment (Windows PowerShell)
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install dependencies
pip install -r requirements.txt

# 3. Run the app from the project root
streamlit run main.py
```

The app opens at `http://localhost:8501`.

On macOS/Linux, activate with `source .venv/bin/activate` and run the same `streamlit run main.py`.

> If PowerShell blocks activation, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` for the current terminal session.

### Try it immediately

On the Dashboard, click **▶ Load demo dataset**. The bundled file (`datasets/sample_students.csv`) deliberately contains missing values, duplicates, extra spaces, invalid emails, out-of-range ages/marks and valid rows, so you can exercise every feature in a few clicks.

---

## 🗂️ Project structure

```text
Data clean app/
├── main.py                        # entry point: streamlit run main.py
├── requirements.txt
├── pyproject.toml                 # packaging + pytest/ruff configuration
├── README.md
├── PROJECT_PLAN.md                # approved architecture and roadmap
├── .gitignore
├── .streamlit/
│   └── config.toml                # theme, 200 MB upload limit, no telemetry
├── datasets/
│   ├── sample_students.csv        # messy demo data
│   └── sample_students.xlsx       # same data + a second sheet
├── tests/                         # 66 pytest tests
│   ├── conftest.py
│   ├── test_loaders.py
│   ├── test_cleaning.py
│   ├── test_validation.py
│   ├── test_analysis.py
│   ├── test_services.py
│   └── test_ui.py
└── src/
    └── sahulat/
        ├── __init__.py
        ├── config.py              # immutable Settings + project paths
        ├── errors.py              # typed application exceptions
        ├── schema.py              # expected columns + alias mapping
        ├── utils/                 # pure helpers (text, blank masks, numbers)
        ├── core/                  # dataset, audit, profiler, analyzer, scoring
        │   ├── dataset.py         # raw + working + snapshots/undo
        │   ├── audit.py           # CleaningAction / AuditTrail
        │   ├── profiler.py        # DatasetProfile / ColumnProfile
        │   ├── analyzer.py        # read-only analysis facade
        │   ├── quality.py         # 0–100 quality score
        │   └── issues.py          # Issue / QualityReport
        ├── io/                    # loaders + exporters
        ├── cleaning/              # independent cleaning steps + DataCleaner
        ├── validation/            # validators + ValidationEngine
        ├── services/              # CleaningService, ValidationService,
        │                          # SessionRepository
        └── ui/                    # Streamlit presentation only
            ├── app.py             # StudentDataApp controller
            ├── state.py           # the st.session_state bridge
            ├── theme.py           # custom CSS
            ├── components.py      # reusable cards, tables, flash messages
            └── tabs/              # dashboard, analysis, cleaning,
                                   # validation, comparison, export
```

---

## 🧠 How it works (beginner-friendly OOP)

The app is intentionally split into layers so each class has **one job**.

### The six required classes

| Class | Responsibility |
| --- | --- |
| `DataLoader` | Decide whether a file is CSV or Excel, read it safely, and build a `StudentDataset`. |
| `DataAnalyzer` | Answer questions about the data (profile, missing values, duplicates, quality) **without changing it**. |
| `DataCleaner` | Run cleaning steps and return a new DataFrame plus an audit entry. |
| `DataValidator` | Run validation rules over recognised columns and report invalid rows. |
| `DataExporter` | Convert the cleaned data into downloadable CSV or Excel bytes. |
| `StudentDataApp` | The Streamlit controller: page setup, sidebar, tabs and wiring. |

### The OOP ideas in practice

- **Encapsulation** — `StudentDataset` owns `raw` (untouched upload), `working` (current version) and private `_snapshots` for undo. The UI never edits those DataFrames directly.
- **Abstraction** — `CleaningStep` and `BaseValidator` are abstract base classes. Each subclass only implements the one operation that makes it unique (`apply()` or `reason()`).
- **Inheritance + polymorphism** — `WhitespaceCleaner`, `TextStandardizer`, `DuplicateHandler` and `MissingValueHandler` all share the `CleaningStep` contract. `EmailValidator`, `AgeValidator`, `MarksValidator` and `RequiredFieldValidator` all share `BaseValidator`. The engine can run them all the same way.
- **Composition** — `DataCleaner` *has* the individual cleaners; `DataAnalyzer` *has* a `Profiler` and a `QualityScorer`; `SessionRepository` *has* the loader, analyzer, cleaner, exporter and services.
- **Reusability** — text helpers, blank masks and number parsing live in `utils/` and are used by profiling, cleaning and validation.
- **Separation of concerns** — `ui/` only renders; `services/` orchestrates; `cleaning/` and `validation/` contain rules; `core/` owns state and metrics; `io/` handles files.

### Why the original is never overwritten

1. `DataLoader` stores the upload in `dataset.raw`.
2. Every cleaning step returns a **new** DataFrame; nothing is mutated in place.
3. `StudentDataset.commit()` saves a snapshot of the previous `working` frame, then replaces `working`.
4. `undo()` restores the latest snapshot; `reset()` copies `raw` back into `working`.
5. The Comparison tab and Excel `Summary` sheet read from both versions.

---

## 🔍 Cleaning rules

Cleaning order is deliberate: **text → duplicates → missing values**.

- **Extra spaces** — trims, collapses repeated spaces and removes invisible characters (non-breaking spaces, zero-width spaces, tabs, BOM).
- **Names** — Title Case, removes honorifics (`Mr`, `Dr`, …), strips digits/punctuation, restores `Mc`/`Mac` and apostrophes (`O'Brien`), preserves Unicode letters.
- **Emails** — trimmed and lower-cased (never invented or rewritten beyond case).
- **Categories** — maps gender spellings (`m`, `male`, `boy` → `Male`) and normalises short sections (`a` → `A`).
- **Duplicates** — exact or key-based (`student_id`, `email`, `name`, or any chosen columns), keeping first or last occurrence.
- **Missing values** — per column: leave as is, drop affected rows, or fill with mean / median / mode / `0` / `Unknown`.

Statistical fills for **age** and **marks** are clamped to the configured valid range, so filling a blank can never create a new out-of-range value.

---

## ✅ Validation rules

| Rule | What is flagged |
| --- | --- |
| Required field | Blank student name or email. |
| Email format | Missing `@`, spaces, multiple `@`, consecutive dots, no domain suffix, invalid domain ending, invalid characters. |
| Age | Non-numeric, fractional, or outside `age_min`–`age_max` (default **5–100**). |
| Marks | Non-numeric, or outside `marks_min`–`marks_max` (default **0–100**). |
| Duplicate email / student ID | Reported as **warnings**, not errors, because they may be legitimate shared records. |

Errors are combined per row into an `Issues` column (e.g. `Email: domain has no dot; Age: must be between 5 and 100`). Validation never removes rows. The invalid-records table is exported on its own sheet.

You can change the age and marks ranges in the **sidebar**; validation and export update immediately.

---

## 📥 Export details

**CSV** — UTF-8 with BOM so Excel opens accented characters correctly.

**Excel** — four formatted sheets:

1. `Clean_Data` — the current working dataset.
2. `Invalid_Records` — rows failing validation, with source row numbers and reasons.
3. `Cleaning_Log` — every action, time, affected rows/cells and summary.
4. `Summary` — original vs cleaned metrics and quality score.

Downloaded filenames look like `students_cleaned.xlsx`; the original file is never overwritten.

---

## 🧪 Running the tests

```powershell
python -m pytest
```

The suite covers:

- schema alias mapping and leading-zero preservation,
- CSV encoding/delimiter handling and Excel sheet selection,
- empty, header-only and unsupported files,
- every cleaner, including clamping and a no-mutation guarantee,
- every validator plus combined reasons and duplicate warnings,
- profiling, duplicate groups and quality-score bounds,
- the full service pipeline, undo/reset, settings changes and both exporters,
- Streamlit UI boots, loads the demo dataset and applies a cleaning action.

Expected result: **66 passed**.

---

## 🧰 Configuration

Defaults live in `src/sahulat/config.py` (`Settings`, a frozen dataclass):

| Setting | Default |
| --- | --- |
| Supported extensions | `.csv`, `.xlsx`, `.xlsm` |
| Maximum upload | 200 MB |
| Age range | 5–100 |
| Marks range | 0–100 |
| Preview rows | 100 |
| Undo snapshots | 15 |

Quality-score weights (missing 25, duplicates 20, validation 25, formatting 20, schema 10) are also configurable there. Use `Settings().with_updates(...)` to create a modified copy; the sidebar does this through `SessionRepository.update_settings()`.

---

## 🛠️ Troubleshooting

| Symptom | Fix |
| --- | --- |
| `streamlit` is not recognised | Activate the virtual environment, then `pip install -r requirements.txt`. |
| `ModuleNotFoundError: sahulat` | Run `streamlit run main.py` from the project root. `main.py` adds `src/` to the path automatically. |
| Accented characters look wrong | The loader tries UTF-8, UTF-8 BOM, Windows-1252 and Latin-1 automatically. Re-save the file as UTF-8 CSV if needed. |
| Password-protected workbook | Remove the password in Excel and upload again. |
| No columns recognised | Rename headings to something close to `Student Name`, `Email`, `Age`, `Marks` (aliases such as `Full Name`, `Roll No`, `Score`, `Email Address` also work). |

---

## 📌 Design decisions

- **Flag, don't delete.** Only duplicates and explicitly chosen missing-value strategies remove rows.
- **Read as text.** Files load with `dtype=object` so IDs keep leading zeros; numbers are parsed only when needed.
- **Alias mapping.** `StudentSchema` recognises common headings but preserves unmapped columns untouched.
- **Snapshot-based undo.** A bounded snapshot stack keeps memory predictable on large files.
- **Advisory quality score.** Transparent deductions make it obvious why the number moved.
- **No hidden state.** The UI talks to one testable `SessionRepository`; all logic is importable without Streamlit.

---

## 📄 License

Created as an educational project. Use and adapt it freely.
=======
# Sahulat_Student_Data_Clean
>>>>>>> 6edb84351e39c53cc4e4130f11b5a714ff45e82b
