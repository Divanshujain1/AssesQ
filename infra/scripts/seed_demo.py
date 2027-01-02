"""Seed a safe local synthetic demo without credentials or real student data."""

from app.db.session import get_db


def seed() -> None:
    db = get_db()
    db.users.update({
        "faculty-demo": {"id": "faculty-demo", "role": "faculty", "institution_id": "demo-institution"},
        "student-demo-1": {"id": "student-demo-1", "role": "student", "institution_id": "demo-institution"},
        "student-demo-2": {"id": "student-demo-2", "role": "student", "institution_id": "demo-institution"},
    })
    db.courses["course-demo"] = {"id": "course-demo", "owner_id": "faculty-demo", "institution_id": "demo-institution", "code": "DEMO-101", "name": "Synthetic Demo Course"}
    for student in ("student-demo-1", "student-demo-2"):
        db.enrolments[(student, "course-demo")] = {"student_id": student, "course_id": "course-demo"}


if __name__ == "__main__": seed()
