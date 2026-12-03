# AI Usage

Each team member describes which AI tools they used, for what, and what they checked or changed
themselves. Changes are merged through pull requests checked by CI (`.github/workflows/`).

## @llifwx

- **Tools:** Claude Code (CLI).
- **Used for:** writing tests, i18n strings, drafting `docs/` (aim, SWOT, ER/use-case diagrams from the SQLAlchemy models).
- **Checked / changed:**
  - **README claim corrected.** The AI's first draft said the language switcher is "in the header".
    I searched the code: `LocaleSwitcher` is rendered only in
    `frontend/src/pages/login/ui/login-page.tsx`, so I changed the README to "on the login page".
  - **Unverifiable statement removed.** The draft of this file said that every change was tested
    manually in the browser and that no data was ever pasted into AI. We could not prove that for
    the whole team, so I replaced it with a fact that can be checked: PRs are verified by CI
    (`.github/workflows/ci.yml`).
  - **ER diagram checked against the code.** Every table, foreign key and enum in
    `docs/er-diagram.md` was compared with `backend/app/modules/*/models.py`. For example, the
    `attendance.source` values `TEACHER | SELF` come from the `CheckConstraint` in
    `attendance/models.py`, not from a guess.
  - **Translations checked.** A script compared the keys in `frontend/messages/{en,ru,kk}.json`.
    All three files have 876 keys and none are missing, so the "multi-language: works" status in
    the README is backed by data.
  - **Team table.** Contributions in the README were taken from `git log` (commit authors and PR
    titles). They were not written from memory.

## TODO (`aru`)

- **Tools:** TODO
- **Used for:** TODO
- **Checked / changed:** TODO

## @Olzhas7-asg

- **Tools:** TODO
- **Used for:** TODO
- **Checked / changed:** TODO

## @AzamatZhambayev

- **Tools:** Claude Code (CLI).
- **Used for:** writing the extended backend tests (`backend/tests/test_extended.py`, 20 tests)
  and the GPA calculator tests (`backend/tests/test_gpa_calculator.py`,
  `frontend/src/features/grade-forecast/ui/grade-forecast-page.test.tsx`); the pre-commit hook
  (`.githooks/pre-commit`); setting up required CI checks and branch protection on GitHub;
  merging the teammates' projects into one branch; explaining the code.
- **Checked / changed:**
  - **Tests run.** `backend/tests/test_database.py` (10 tests), `test_extended.py` (20) and the
    GPA tests (21 backend, 12 frontend) were run against a local PostgreSQL test database. After
    the merge backend 388 and frontend 179 tests pass; ruff, lint, typecheck and the production
    build pass.
  - **GPA tests checked by breaking the code.** The calculator code was temporarily changed (a
    grade boundary, the admission threshold, credit weighting, rounding of the exam mark, page
    logic) to see whether the tests fail. Two tests were too weak (one read its thresholds from
    the code it was testing; one did not check rounding) and were fixed until every change was
    caught. The code was restored afterwards.
  - **Pre-commit hook.** It runs ruff and all backend tests; it stopped one commit that failed
    ruff.
  - **Test updated after the merge.** The page now shows translated error messages, so one
    frontend test expects the translated text instead of the server's text.

## @m0nkrus1 — Backup, Restore & Benchmarking (`ops/backup/`)

This document records how AI assistance was used to design, implement, and verify the PostgreSQL backup, restore, and benchmarking tooling in `ops/backup/`.

### Scope of AI-Assisted Work

1. **Automated Backup & Retention (`ops/backup/smart_backup.sh`)**
   - Implemented custom-format PostgreSQL dumps (`pg_dump -Fc`) inside the `postgres` Docker Compose service.
   - Added immediate archive integrity verification (`pg_restore --list`) and 7-day local retention cleanup (`find ... -mtime +7 -delete`).

2. **Disaster Recovery & Verification (`ops/backup/restore.sh`, `ops/backup/counts.sql`, `ops/backup/demo.sh`)**
   - Built an interactive restore script with explicit `YES` confirmation, `createdb` fallback, `pg_restore --clean --if-exists --no-owner`, `backend` service restart, `/ready` health-check polling, and per-table row-count verification via `ops/backup/counts.sql`.
   - Created `ops/backup/demo.sh` for end-to-end disaster simulation (`drop` -> `restore` -> `diff` row counts).

3. **Performance & Compression Benchmarking (`ops/backup/measure.sh`, `ops/backup/bench.sh`, `ops/backup/bench_z.sh`)**
   - `measure.sh`: Repeated backup/drop/restore timing runs (`ops/backup/results/timings.csv`, ~0.2s backup, ~3.0–3.1s restore, 31 KB dump, `counts_match=YES`).
   - `bench.sh`: Synthetic scale benchmark across 10k–1M rows comparing `-Fc`, `-Fc -Z0`, and `-Fd -j 4` (`ops/backup/results/bench.csv`).
   - `bench_z.sh`: Compression level comparison (`-Z 0, 1, 3, 6, 9`) on 1M rows (`ops/backup/results/bench_z.csv`), showing `-Z 1` achieves 42 MB in 0.6s vs 41 MB in 1.7s at `-Z 6`.

### Human Review & Verification

- All scripts were executed and verified locally against the Docker Compose `postgres` and `backend` services by the author (`RR`).
- Benchmark CSV outputs (`ops/backup/results/*.csv`) and restore row-count checks were generated from actual local runs.
