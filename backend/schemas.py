
from pydantic import BaseModel, EmailStr, Field


class StudentRegister(BaseModel):
    full_name: str = Field(min_length=2, max_length=100)
    roll_number: str
    email: EmailStr
    department: str
    year: int = Field(ge=1, le=5)
    password: str = Field(min_length=8)


class UserLogin(BaseModel):
    identifier: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class ComplaintCreate(BaseModel):
    description: str = Field(min_length=10, max_length=5000)


class ComplaintStatusUpdate(BaseModel):
    status: str
