# schemas.py
# Pydantic models used by FastAPI to validate request bodies.

from pydantic import BaseModel, EmailStr, Field
from decimal import Decimal
from typing import Optional


# User

class UserCreate(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=1, max_length=120)
    role_id: int


class UserPut(BaseModel):
    # PUT = replace the resource (all fields required)
    email: EmailStr
    full_name: str = Field(min_length=1, max_length=120)
    role_id: int


class UserPatch(BaseModel):
    # PATCH = partial update (all fields optional)
    email: Optional[EmailStr] = None
    full_name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    role_id: Optional[int] = None


# Product

class ProductCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    price: Decimal
    category_id: int