from pydantic import BaseModel
from typing import Optional, Any
from uuid import UUID
from datetime import datetime

class RunCreate(BaseModel):
    instructions: str

class ToolCallOut(BaseModel):
    id: UUID
    tool_name: str
    arguments: Any
    result: Any
    error: Optional[str] = None
    created_at: datetime
    model_config = {"from_attributes": True}

class StepOut(BaseModel):
    id: UUID
    type: str
    status: str
    input: Any
    output: Any
    error: Optional[str] = None
    attempt: int
    created_at: datetime
    finished_at: Optional[datetime] = None
    tool_calls: list[ToolCallOut] = []
    model_config = {"from_attributes": True}

class RunOut(BaseModel):
    run_id: UUID
    status: str
    instructions: str
    result: Optional[str] = None
    error: Optional[str] = None
    created_at: datetime
    steps: list[StepOut] = []

    @classmethod
    def from_orm_run(cls, run):
        return cls(
            run_id=run.id,
            status=run.status,
            instructions=run.instructions,
            result=run.result,
            error=run.error,
            created_at=run.created_at,
            steps=run.steps,
        )
