import json, uuid, asyncio
from datetime import datetime
from openai import AsyncOpenAI
from sqlalchemy import select
from app.config import settings
from app.db.session import AsyncSessionLocal
from app.db.models import Run, Step, ToolCall, Artifact
from app.tools import TOOLS

client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY, base_url=settings.OPENAI_BASE_URL)

async def _pub(redis, run_id, event, data):
    payload = json.dumps({"event": event, "run_id": run_id, "data": data, "ts": datetime.utcnow().isoformat()})
    await redis.publish(f"trace:{run_id}", payload)

async def execute_run(ctx, run_id: str):
    redis = ctx["redis"]
    async with AsyncSessionLocal() as db:
        res = await db.execute(select(Run).where(Run.id == uuid.UUID(run_id)))
        run = res.scalar_one_or_none()
        if not run: return

        run.status = "running"
        await db.commit()
        await _pub(redis, run_id, "run_started", {"status": "running"})

        messages = [{"role": "user", "content": run.instructions}]
        tools_schema = [t["openai_schema"] for t in TOOLS.values()]

        for iteration in range(10):
            llm_step = Step(id=uuid.uuid4(), run_id=run.id, type="llm_call", status="running", input={"messages_count": len(messages), "iteration": iteration})
            db.add(llm_step)
            await db.commit()
            await _pub(redis, run_id, "step_started", {"step_id": str(llm_step.id), "type": "llm_call"})

            try:
                response = await client.chat.completions.create(model=settings.OPENAI_MODEL, messages=messages, tools=tools_schema, tool_choice="auto")
            except Exception as e:
                llm_step.status = "failed"; llm_step.error = str(e); llm_step.finished_at = datetime.utcnow()
                run.status = "failed"; run.error = str(e)
                await db.commit()
                await _pub(redis, run_id, "run_finished", {"status": "failed", "error": str(e)})
                return

            choice = response.choices[0]
            msg = choice.message
            llm_step.output = {"content": msg.content, "finish_reason": choice.finish_reason}
            llm_step.status = "completed"; llm_step.finished_at = datetime.utcnow()
            await db.commit()
            await _pub(redis, run_id, "step_finished", {"step_id": str(llm_step.id), "finish_reason": choice.finish_reason})

            if choice.finish_reason == "stop" or not msg.tool_calls:
                run.status = "completed"; run.result = msg.content or ""
                db.add(Artifact(run_id=run.id, name="final_answer", data=run.result))
                await db.commit()
                await _pub(redis, run_id, "run_finished", {"status": "completed", "result": run.result})
                return

            messages.append({"role": "assistant", "content": msg.content, "tool_calls": [
                {"id": tc.id, "type": "function", "function": {"name": tc.function.name, "arguments": tc.function.arguments}}
                for tc in msg.tool_calls
            ]})

            for tc in msg.tool_calls:
                tool_name = tc.function.name
                try: args = json.loads(tc.function.arguments)
                except: args = {}

                ts = Step(id=uuid.uuid4(), run_id=run.id, type="tool_call", status="running", input={"tool": tool_name, "args": args})
                db.add(ts)
                await db.commit()
                await _pub(redis, run_id, "tool_called", {"step_id": str(ts.id), "tool": tool_name, "args": args})

                tr = ToolCall(id=uuid.uuid4(), step_id=ts.id, tool_name=tool_name, arguments=args)
                db.add(tr)

                try:
                    info = TOOLS.get(tool_name)
                    if not info: raise ValueError(f"Unknown tool: {tool_name}")
                    if info["async"]:
                        result = await info["fn"](**args)
                    else:
                        loop = asyncio.get_event_loop()
                        result = await loop.run_in_executor(None, lambda: info["fn"](**args))
                    tr.result = result; ts.output = result; ts.status = "completed"
                except Exception as e:
                    tr.error = str(e); ts.error = str(e); ts.status = "failed"; result = {"error": str(e)}

                ts.finished_at = datetime.utcnow()
                await db.commit()
                await _pub(redis, run_id, "tool_result", {"step_id": str(ts.id), "tool": tool_name, "result": result})
                messages.append({"role": "tool", "tool_call_id": tc.id, "content": json.dumps(result)})

        run.status = "failed"; run.error = "Max iterations exceeded"
        await db.commit()
        await _pub(redis, run_id, "run_finished", {"status": "failed", "error": "Max iterations exceeded"})
