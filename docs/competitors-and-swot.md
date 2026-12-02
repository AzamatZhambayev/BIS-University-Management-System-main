# Competitor Analysis and SWOT

## Competitors

| System | Type | Strengths | Weaknesses compared to our system |
|---|---|---|---|
| **Platonus** | Kazakhstani university information system | Widely used in Kazakhstan, covers the full academic process, follows national regulations | Heavy and complex interface, closed source, licensed per university, hard to customize |
| **Moodle** | Open-source LMS | Free, huge plugin ecosystem, strong course content and quizzes | Focus is learning content, not registration/timetable/rooms; dated UI; needs plugins and admin effort |
| **Canvas LMS** | Commercial / open-core LMS | Modern UI, good grading and mobile app | Paid cloud hosting, no built-in section registration with timetable conflict checks |
| **Google Classroom** | Free cloud classroom tool | Very easy to start, integrates with Google Workspace | No registration, timetable, rooms or transcript; data stored with a third party |

**Our position:** a lightweight, self-hosted system that joins *administration* (catalog, sections,
rooms, registration with conflict checks) with *daily teaching* (attendance, grades, materials,
messages) in one modern interface in English, Russian and Kazakh.

## SWOT

| | Helpful | Harmful |
|---|---|---|
| **Internal** | **Strengths**<br>• One system for registration, timetable, attendance and grades<br>• Conflict and capacity checks enforced in DB transactions<br>• Trilingual UI (en/ru/kk)<br>• Modern stack (FastAPI, Next.js, PostgreSQL), Docker deployment<br>• Security basics: Argon2, rotating refresh tokens, RBAC, login throttling<br>• Automated tests, CI and backup/restore scripts | **Weaknesses**<br>• Small team, limited time for features<br>• No mobile app<br>• No integration with national systems or payment<br>• Not load-tested at real university scale<br>• No SSO (Microsoft/Google) |
| **External** | **Opportunities**<br>• Universities want simpler and cheaper alternatives to legacy systems<br>• Demand for Kazakh-language software<br>• Can add LMS features (assignments, quizzes) and analytics<br>• Can be offered to colleges and small universities | **Threats**<br>• Established systems (Platonus, Moodle) already adopted<br>• Universities must follow Ministry reporting requirements<br>• Personal data protection laws raise security and compliance requirements<br>• Free tools (Google Classroom) cover simple needs |
