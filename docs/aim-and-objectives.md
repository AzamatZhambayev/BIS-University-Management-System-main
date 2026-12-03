# Aim and Objectives

## Aim

Build a web-based University Management System that lets a university run one academic term in
a single place: course catalog, sections and timetable, student registration, attendance, grades,
course materials, news and communication, for three roles: administrator, teacher and student.

## Objectives

1. **Academic catalog.** Let administrators manage semesters, courses, rooms and course sections
   with weekly meetings, capacity and an assigned teacher.
2. **Registration without conflicts.** Let students register for sections while the system
   enforces capacity, semester eligibility and timetable/room clashes in the database transaction.
3. **Timetable.** Give every student and teacher a personal weekly schedule built from their
   sections.
4. **Attendance.** Let teachers mark attendance per class and open a short self check-in with a
   rotating code; let students see their attendance rate.
5. **Grades.** Let teachers enter attestation 1, attestation 2 and final exam scores; let students
   see a transcript.
6. **Materials and communication.** Course materials per section, admin news feed, teacher–student
   direct messages and a support chat with the administrator.
7. **Security.** Argon2 password hashing, JWT access tokens with rotating refresh tokens, role-based
   access on every endpoint, login throttling, no secrets in the repository.
8. **Usability.** Interface in three languages (English, Russian, Kazakh), search on catalog and
   management pages, a separate admin panel.
9. **Reliability.** Docker Compose deployment, Alembic migrations, automated tests in CI, and
   PostgreSQL backup/restore scripts with verification (`ops/backup/`).
