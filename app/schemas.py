from typing import List, Optional

from pydantic import BaseModel, Field, field_validator

from app.departments import DEPARTMENTS


class ItemIn(BaseModel):
    name: str = Field(min_length=1, max_length=200, examples=["bananas"])
    quantity: float = Field(default=1, ge=0, examples=[2])
    # If given it is used as is (the user may have set it); otherwise it is guessed
    category: Optional[str] = Field(default=None, examples=["Produce"])

    @field_validator("category")
    @classmethod
    def known_department(cls, value):
        if value is not None and value not in DEPARTMENTS:
            raise ValueError(f"category must be one of {DEPARTMENTS}")
        return value


class GroupItem(BaseModel):
    name: str
    quantity: float


class CategorizeRequest(BaseModel):
    items: List[ItemIn] = Field(max_length=200)


class CategorizedItem(BaseModel):
    name: str
    quantity: float
    department: str = Field(examples=["Produce"])
    # provided = sent by the caller, usda = USDA API, keyword = local rules,
    # llm = local language model, default = no match
    source: str = Field(examples=["usda"])


class CategorizeResponse(BaseModel):
    items: List[CategorizedItem]


class DepartmentGroup(BaseModel):
    department: str
    items: List[GroupItem]
    item_count: int
    total_quantity: float


class SummaryResponse(BaseModel):
    departments: List[DepartmentGroup]
    total_items: int
    # Plain text, ready to send with the Telegram adapter
    text: str


class ErrorResponse(BaseModel):
    detail: str
