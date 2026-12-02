from datetime import datetime
from pydantic import AliasChoices, BaseModel, EmailStr, Field, field_validator
from app.schemas.input import StrictInput


class UserRegister(StrictInput):
    full_name: str = Field(min_length=2, max_length=100,
                           validation_alias=AliasChoices("full_name", "name"))
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Password must not exceed 72 bytes.")
        return value


class UserLogin(StrictInput):
    email: EmailStr
    password: str = Field(min_length=1, max_length=72)


class UserOut(BaseModel):
    id: str
    full_name: str
    email: EmailStr
    created_at: datetime
