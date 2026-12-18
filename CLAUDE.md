# Version
2

# Coding Rules (Pointer)

This project's rules live in two files in the project root:

- `CODING_RULES.md` — code quality and conventions. BINDING for all code work in
  this repository, always.
- `IMPLEMENTATION_FLOW.md` — the end-to-end flow to follow when planning and
  implementing a change (checks, gates, Definition of Done).

MANDATORY: Before writing or editing ANY code, you MUST Read BOTH files in full
**in the current session**. Do not rely on memory of a previous session, a
summary, or partial reads.

If you are about to make a code change and have not read both files in this
session: STOP, read them, then continue.

An external tool may orchestrate the implementation itself. When a skill or run
states that the implementation is orchestrated, ignore `IMPLEMENTATION_FLOW.md`
entirely — the orchestrator runs those steps as its own phases. `CODING_RULES.md`
stays binding either way.

Do not inline rules back into this file and do not use `@import` for either file —
they are intentionally referenced, not imported.

# graphify

This project's code directory is `.` (the repo root): `engine/`, `gui/`, `main.py`,
`app_logger.py`, `tests/`. `.graphifyignore` keeps docs and non-code out of the graph.
Refresh by hand with `tools\graphify_update.bat`.


# CLAUDE.md — FastCalculator

Numi-style desktop calculator. `,` and `.` are both the decimal point; English +
German word operators; live multi-line notepad (PySide6).

## Rules sources

Full rules: `D:\GIT\BenjaminKobjolke\claude-code\coding-rules\COMMON_RULES.md`
and `PYTHON_RULES.md`. Key points enforced here:

- **uv** manages the env; `pyproject.toml` is the single source of truth; commit `uv.lock`.
- Python pinned `>=3.11,<3.13`.
- Type hints on all public APIs. `mypy --strict` + `ruff` must pass (`update.bat`).
- Typed returns, never bag-of-keys dicts across boundaries → `EvalResult` (`engine/result.py`).
- Central logger `AppLogger` (`app_logger.py`); never `print()` or `logging.getLogger` directly.
- Max 300 lines per file. No god classes.
- TDD: write failing tests first, then implement. Unit **and** integration tests (`tests/`).
- KISS / DRY / YAGNI.

## Architecture

- `engine/` — pure, stdlib-only expression engine. **No GUI, no third-party imports.**
  - `preprocess.py` — `,`→`.`, `;`→`,`, word operators (longest-match), `^`→`**`.
  - `evaluator.py` — `evaluate(line, scope)`; `ast.parse` + **whitelist walker** (the security boundary). Never `eval`/`exec`.
  - `words.py` / `functions.py` — data-only maps; extend by adding entries.
- `gui/` — `document_evaluator.py` is **Qt-free** (unit-tested); `main_window.py` is the PySide6 window.
- `main.py` — entry point.

## Conventions specific to this project

- `,` and `.` are always the decimal point. Multi-arg functions therefore use
  `;` as the argument separator (`min(3;9;1)`), rewritten to `,` in preprocessing.
- `^` is power (rewritten to `**`), never bitwise XOR.
- The AST walker whitelist is the security boundary — new node types are rejected
  by default. Add to the whitelist only with matching security-rejection tests.
- Variable scope is owned by the caller (GUI), passed into `evaluate()`; the
  engine holds no global state.

### Planning: suggested answers in todos

When a todo lists `Open questions for the plan:`, `/tickets:plan` uses any suggested answer for a listed question and records that choice under the plan's assumptions instead of asking the human to confirm it. Read the title and surrounding todo text for the suggestion as well as the question itself: examples include `e.g. $total`, `full bar in a warning color is suggested`, `the whole document above is suggested`, and `case-insensitive matching`.

Still ask when your own recommendation differs from the suggested answer: name the conflict and the code fact behind your recommendation. Still ask a listed question with no suggested answer when its answer would materially change the design. A list of alternatives without a suggested answer does not settle the question.

This rule applies to Fast Calculator planning only.

## Commands

```
install.bat                      # setup + tests
start.bat                        # run GUI
tools\run_tests.bat              # unit tests
tools\run_integration_tests.bat  # integration tests
update.bat                       # deps upgrade + ruff + mypy + tests
tools\build.bat                  # PyInstaller onefile -> dist\FastCalculator.exe
tools\get_version.bat            # print version.txt
tools\increment_version.bat      # bump patch in version.txt + pyproject.toml
tools\graphify_update.bat        # refresh and smoke-test the code graph
```

Release process (notes, translation, publish): `docs\CREATE_NEW_RELEASE.md`.
`version.txt` is the version source of truth.

## Code Analysis

After implementing new features or making significant changes, run the code analysis:

```bash
powershell -Command "cd 'D:\GIT\BenjaminKobjolke\calculator'; cmd /c '.\tools\analyze_code.bat'"
```

Results are written to `code_analysis_results/` as **per-rule CSV files** (e.g.
`max_lines_per_file.csv`, `ruff_analyze.csv`, `pmd_duplicates.csv`) — a missing
CSV means that rule found nothing. Fix any reported issues before committing.
Auto-fix Ruff issues with `tools\fix_ruff_issues.bat` (preview:
`fix_ruff_issues_dry_run.bat`).
