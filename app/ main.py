from fastapi import FastAPI
from contextlib import asynccontextmanager
from app.db.session import init_db
from app.api.runs import router as runs_router
from app.api.ws import router as ws_router

@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield

app = FastAPI(
    title="Agent Orchestrator",
    description="Production-grade AI workflow orchestrator with live trace",
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(runs_router)
app.include_router(ws_router)

@app.get("/health")
async def health():
    return {"status": "ok"}
