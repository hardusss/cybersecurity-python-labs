from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from labs.lab03.config import MAX_ID, UNIT, VALUE_MAX, VALUE_MIN

Status = Literal["new", "in_progress", "done"]


class InputModel(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")


class CategoryCreate(InputModel):
    name: str = Field(min_length=2, max_length=40, examples=["siem"])


class CategoryRead(BaseModel):
    id: int
    name: str


class RecordCreate(InputModel):
    code: str = Field(min_length=3, max_length=40, examples=["V09-09"])
    title: str = Field(
        min_length=3,
        max_length=120,
        examples=["Вимірювання опрацювання 09"],
    )
    category_id: int = Field(gt=0, le=MAX_ID, strict=True, examples=[1])
    value: float = Field(
        ge=VALUE_MIN,
        le=VALUE_MAX,
        allow_inf_nan=False,
        strict=True,
        description=f"Тривалість опрацювання, {UNIT}",
        examples=[12.5],
    )
    status: Status


class RecordReplace(RecordCreate):
    pass


class RecordRead(RecordCreate):
    id: int
    category_name: str


class StudentRead(BaseModel):
    student_name: str
    group_name: str
    variant_number: int


class ErrorMessage(BaseModel):
    detail: str
