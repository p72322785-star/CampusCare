from pydantic import BaseModel


class ComplaintCreate(BaseModel):
    student_name: str
    department: str
    description: str