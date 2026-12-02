# Use-Case Diagram

Three actors, matching the roles in `backend/app/modules/auth/models.py` (`ADMIN`, `TEACHER`, `STUDENT`).

```mermaid
flowchart LR
    Student([Student])
    Teacher([Teacher])
    Admin([Administrator])

    subgraph UMS[University Management System]
        UC1(Log in / log out / change password)
        UC2(Browse and search course catalog)
        UC3(Register for / drop a section)
        UC4(View weekly schedule)
        UC5(Self check-in with attendance code)
        UC6(View attendance rate)
        UC7(View grades / transcript)
        UC8(Download course materials)
        UC9(Read news)
        UC10(Message teacher / student)
        UC11(Support chat)
        UC12(Mark attendance / open check-in)
        UC13(Enter grades)
        UC14(Upload course materials)
        UC15(View section roster)
        UC16(Manage semesters, courses, rooms)
        UC17(Manage sections and meetings)
        UC18(Manage students and staff accounts)
        UC19(Manage registrations)
        UC20(Publish news)
        UC21(Answer support chat)
    end

    Student --- UC1 & UC2 & UC3 & UC4 & UC5 & UC6 & UC7 & UC8 & UC9 & UC10 & UC11
    Teacher --- UC1 & UC4 & UC8 & UC9 & UC10 & UC11 & UC12 & UC13 & UC14 & UC15
    Admin --- UC1 & UC2 & UC9 & UC16 & UC17 & UC18 & UC19 & UC20 & UC21

    UC3 -. include .-> UC22(Check capacity and timetable conflicts)
    UC17 -. include .-> UC23(Check room booking conflicts)
```
