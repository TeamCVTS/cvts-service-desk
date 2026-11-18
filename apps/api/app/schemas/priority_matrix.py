from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class MatrixCell(BaseModel):
    impact: str = Field(pattern="^(low|medium|high)$")
    urgency: str = Field(pattern="^(low|medium|high)$")
    priority: str = Field(pattern="^(low|normal|high|urgent)$")


class MatrixCellOut(MatrixCell):
    matrix_id: UUID
    updated_at: datetime

    class Config:
        from_attributes = True


class MatrixUpsert(BaseModel):
    rows: list[MatrixCell]