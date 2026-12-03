# University Management System

| | |
|---|---|
| Lecture time | Thu 8:00-11:00 |
| Group | 7/ University Management System |
| Team | University Management System |
| Project | University Management System |

| Student ID | GitHub | Contribution |
|---|---|---|
| 24B032062 | [@llifwx](https://github.com/llifwx) | Backend core (modular FastAPI, auth, registrations), Next.js frontend skeleton, full production server setup (VM, Docker, Caddy HTTPS, domain, autodeploy from `deploy` branch — see `DEPLOY.md`), GitHub Actions CI, transcript & attestation, news, attendance + self check-in |
| 24B031782 | [@suhpaek](https://github.com/suhpaek) | Student profiles, support chat, i18n (en/ru/kk), room scheduling, course materials, UI fixes |
| TODO | [@m0nkrus1](https://github.com/m0nkrus1) | PostgreSQL backup/restore, verification and benchmarks (`ops/backup/`) |
| 24B031949 | [@Olzhas7-asg](https://github.com/Olzhas7-asg) | Tests (`Feature/tests`) |

## What the system does

University Management System is a website where a university runs its semester. It is used by
three kinds of people, and each sees their own menu after signing in.

**Students** can:
- browse and search the course catalog and see each section's teacher, time, room and free seats;
- register for a section — the system refuses if it is full or clashes with their timetable;
- see their weekly schedule, grades (attestation 1, 2, final exam) and transcript;
- check in to a class with the code the teacher shows on screen, and track their attendance rate;
- download course materials, read university news, message teachers and contact support.

**Teachers** can:
- see their sections, rosters and teaching schedule;
- mark attendance or open a short self check-in with a rotating code;
- enter grades, upload course materials and message students.

**Administrators** (admin panel) can:
- manage semesters, courses, rooms, sections and their weekly meetings;
- create student, teacher and admin accounts;
- manage registrations, publish news and answer support chat;
- see totals and charts on the admin dashboard.

The interface is available in **English, Russian and Kazakh**.

## Demo components

| Component | Status | Where |
|---|---|---|
| 5+ functions | ✅ Works | Registration with conflict checks, weekly schedule, attendance + self check-in, grades/transcript, course materials, news, messaging, support chat |
| Multi-language | ✅ Works | English, Russian, Kazakh — `frontend/messages/{en,ru,kk}.json`, language switcher on the login page |
| Search | ✅ Works | Course catalog search (`frontend/src/entities/course/lib/search-courses.ts`), search on student, course and registration management pages |
| Admin panel | ✅ Works | `/admin` routes (`frontend/app/(dashboard)/admin`) with dashboard and management pages (`frontend/src/pages/*-management`, `admin-dashboard`) |

## How to run

You need [Docker Desktop](https://www.docker.com/products/docker-desktop/) and Git.

```bash
git clone https://github.com/llifwx/University-Management-System.git
cd University-Management-System
cp .env.example .env
```

Open `.env` and fill in:
- `POSTGRES_PASSWORD` — any password for the local database;
- `JWT_SECRET` — a random string, generate it with
  `python -c "import secrets; print(secrets.token_urlsafe(48))"`;
- `BOOTSTRAP_ADMIN_EMAIL` and `BOOTSTRAP_ADMIN_PASSWORD` — your admin login (password 12+ characters);
- `SEED_PASSWORD` — password for the demo accounts (12+ characters).

Then start everything and create the admin and demo data:

```bash
docker compose up --build -d
docker compose exec backend .venv/bin/python -m scripts.bootstrap_admin
docker compose exec backend .venv/bin/python -m scripts.seed
```

Open <http://localhost:3000> and sign in.

| Account | Email | Password |
|---|---|---|
| Admin | your `BOOTSTRAP_ADMIN_EMAIL` | your `BOOTSTRAP_ADMIN_PASSWORD` |
| Teachers | `teacher1@demo.example.edu` … `teacher3@demo.example.edu` | your `SEED_PASSWORD` |
| Students | `student1@demo.example.edu` … `student4@demo.example.edu` | your `SEED_PASSWORD` |

To stop: `docker compose down` (add `-v` to also delete the database).
API documentation (Swagger) is at <http://localhost:8000/docs>.

## How it is built

| Part | Technology | Details |
|---|---|---|
| Frontend | Next.js (App Router), TypeScript, TanStack Query, next-intl (en/ru/kk) | [frontend/README.md](frontend/README.md) |
| Backend | Python 3.12, FastAPI, SQLAlchemy 2 (async), Alembic, Argon2, JWT | [backend/README.md](backend/README.md) |
| Database | PostgreSQL 17 | [ER diagram](docs/er-diagram.md) |
| Deployment | Docker Compose, Caddy (HTTPS), GitHub Actions CI | [DEPLOY.md](DEPLOY.md) |
| Backups | `pg_dump`/`pg_restore` scripts with verification | [ops/backup/](ops/backup/) |

The browser talks only to the Next.js server, which keeps login tokens in HttpOnly cookies and
forwards requests to the FastAPI backend. The backend checks the user's role on every request.

## Repository structure

```text
backend/     FastAPI API, database models, migrations, tests      → backend/README.md
frontend/    Next.js web interface (en/ru/kk)                      → frontend/README.md
docs/        aim and objectives, competitors, SWOT, use-case and ER diagrams
seed/        description of the demo data (script: backend/scripts/seed.py)
ops/backup/  database backup, restore and benchmarks
deploy/      production deployment files
.env.example template for local settings — copy to .env, never commit .env
AI_USAGE.md  how the team used AI tools
```

The source code is in `backend/` and `frontend/` instead of one `src/` folder, because they are
two separately built applications.
