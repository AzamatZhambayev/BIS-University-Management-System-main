# Demo Seed Data (`seed/`)

The executable seeding script lives in `backend/scripts/seed.py` (invoking `backend/scripts/bootstrap_admin.py` for the initial admin account). It runs only when `ENVIRONMENT=development` and reads passwords from environment variables (`SEED_PASSWORD` of 12-128 characters, plus admin credentials from `.env` / `.env.example`).

## What It Creates
- **Admin account:** bootstrapped via `backend/scripts/bootstrap_admin.py` (`BOOTSTRAP_ADMIN_EMAIL` / `BOOTSTRAP_ADMIN_PASSWORD` from `.env`).
- **Teachers (`TEACHER`):** `teacher1@demo.example.edu`, `teacher2@demo.example.edu`, `teacher3@demo.example.edu`
- **Students (`STUDENT`):** `student1@demo.example.edu`, `student2@demo.example.edu`, `student3@demo.example.edu`, `student4@demo.example.edu`
- **Academic data:** 2 semesters (`Fall 2026`, `Spring 2027`), 6 courses (`CS101`, `IS201`, `MA101`, `PH101`, `CS301`, `CS302`), section A for each with weekly meetings, and initial enrollments for `student1` and `student2`.

## How to Run
```bash
# Docker (same command as the main README: the virtualenv in the image)
docker compose exec backend .venv/bin/python -m scripts.seed

# Local, from backend/
uv run python -m scripts.seed
```

## Demo Credentials Policy (Demo Only)
- No real passwords are stored in the repository; all demo accounts use placeholder environment variables (`SEED_PASSWORD`, `BOOTSTRAP_ADMIN_PASSWORD`) configured locally in `.env` (see `.env.example`).
