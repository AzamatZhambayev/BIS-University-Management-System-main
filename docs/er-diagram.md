# ER Diagram

Generated from the SQLAlchemy models in `backend/app/modules/*/models.py`. Only keys and the main
columns are shown.

```mermaid
erDiagram
    users {
        int id PK
        string email UK
        string password_hash
        string role "ADMIN | TEACHER | STUDENT"
        bool is_active
        string full_name
        string department
    }
    auth_sessions {
        uuid id PK
        int user_id FK
        bool revoked
        datetime expires_at
    }
    refresh_tokens {
        string token_hash PK
        uuid session_id FK
    }
    login_failures {
        int id PK
        string email
        string ip
    }
    students {
        int student_id PK
        string student_number UK
        int user_id FK "unique"
        string last_name
        string first_name
        string program
        int year_level
    }
    semesters {
        int semester_id PK
        string name UK
        date start_date
        date end_date
        bool is_active
    }
    courses {
        int course_id PK
        string course_code UK
        string course_title
        int credits
        int ects
    }
    rooms {
        int room_id PK
        string code UK
        string building
        int capacity
    }
    course_sections {
        int section_id PK
        int course_id FK
        int semester_id FK
        int teacher_id FK
        string section_number
        int capacity
    }
    section_meetings {
        int id PK
        int section_id FK
        int room_id FK
        int meeting_day
        time start_time
        time end_time
    }
    registrations {
        int registration_id PK
        int student_id FK
        int section_id FK
        int semester_id FK
        string status
        float attestation_1
        float attestation_2
        float final_exam
        int graded_by FK
    }
    attendance {
        int id PK
        int registration_id FK
        date class_date
        string status
        string source "TEACHER | SELF"
        int marked_by FK
    }
    attendance_check_ins {
        int id PK
        int meeting_id FK
        date class_date
        string secret
        int opened_by FK
        datetime closes_at
    }
    course_materials {
        int id PK
        int section_id FK
        int uploaded_by_id FK
        string category
        string title
    }
    news {
        int id PK
        int author_id FK
        string title
        text body
    }
    message_threads {
        int id PK
        int teacher_id FK
        int student_id FK
    }
    direct_messages {
        int id PK
        int thread_id FK
        int sender_id FK
        text body
    }
    chat_threads {
        int id PK
        int user_id FK "unique"
    }
    chat_messages {
        int id PK
        int thread_id FK
        int sender_id FK
        text body
    }

    users ||--o{ auth_sessions : has
    auth_sessions ||--o{ refresh_tokens : rotates
    users ||--o| students : "student profile"
    courses ||--o{ course_sections : "offered as"
    semesters ||--o{ course_sections : contains
    users |o--o{ course_sections : teaches
    course_sections ||--o{ section_meetings : "meets at"
    rooms |o--o{ section_meetings : hosts
    students ||--o{ registrations : makes
    course_sections ||--o{ registrations : has
    semesters ||--o{ registrations : in
    registrations ||--o{ attendance : records
    section_meetings ||--o{ attendance_check_ins : opens
    course_sections ||--o{ course_materials : has
    users |o--o{ news : writes
    users ||--o{ message_threads : participates
    message_threads ||--o{ direct_messages : contains
    users ||--o| chat_threads : opens
    chat_threads ||--o{ chat_messages : contains
```
