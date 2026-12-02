from datetime import datetime

from pydantic import Field

from app.common.schemas import Code, Input, Output, Title


class CourseCreate(Input):
    course_code: Code
    course_title: Title
    description: str | None = None
    credits: int = Field(ge=1, le=30)
    ects: int | None = Field(default=None, ge=1, le=60)


class CoursePatch(Input):
    course_code: Code | None = None
    course_title: Title | None = None
    description: str | None = None
    credits: int | None = Field(default=None, ge=1, le=30)
    ects: int | None = Field(default=None, ge=1, le=60)


class CourseOut(Output):
    course_id: int
    course_code: str
    course_title: str
    description: str | None
    credits: int
    ects: int | None
    created_at: datetime
