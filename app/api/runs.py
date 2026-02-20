import uuid
from fastapi import APIRouter, Depends, HTTPException, Header
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from app.db.session import get_db
from app.db.models import Run, Step
from app.schemas import RunCreate, RunOut
from app.config import settings

router = APIRouter()

# Eager load helper: runs → steps → tool_calls
RUN_OPTIONS = [selectinload(Run.steps).selectinload(Step.tool_calls)]

async def get_redis_pool():
    from arq.connections import RedisSettings, create_pool
    return await create_pool(RedisSettings.from_dsn(settings.REDIS_URL))

@router.post("/v1/runs", response_model=RunOut)
async def create_run(
    body: RunCreate,
    db: AsyncSession = Depends(get_db),
    idempotency_key: str = Header(None, alias="Idempotency-Key"),
):
    if idempotency_key:
        ex = await db.execute(
            select(Run).where(Run.idempotency_key == idempotency_key).options(*RUN_OPTIONS)
        )
        existing = ex.scalar_one_or_none()
        if existing:
            return RunOut.from_orm_run(existing)

    run = Run(id=uuid.uuid4(), instructions=body.instructions, idempotency_key=idempotency_key, status="pending")
    db.add(run)
    await db.commit()

    res = await db.execute(select(Run).where(Run.id == run.id).options(*RUN_OPTIONS))
    run = res.scalar_one()

    pool = await get_redis_pool()
    await pool.enqueue_job("execute_run", str(run.id))
    await pool.aclose()

    return RunOut.from_orm_run(run)

@router.get("/v1/runs/{run_id}", response_model=RunOut)
async def get_run(run_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(Run).where(Run.id == run_id).options(*RUN_OPTIONS))
    run = res.scalar_one_or_none()
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    return RunOut.from_orm_run(run)

@router.post("/v1/runs/{run_id}/cancel")
async def cancel_run(run_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(Run).where(Run.id == run_id))
    run = res.scalar_one_or_none()
    if not run:
        raise HTTPException(status_code=404, detail="Not found")
    if run.status not in ("pending", "running"):
        raise HTTPException(status_code=400, detail="Cannot cancel")
    run.status = "cancelled"
    await db.commit()
    return {"message": "Cancelled"}
