import asyncio
import httpx
import websockets
import json
import uuid

API_URL = "http://localhost:8001/v1/runs"
WS_URL = "ws://localhost:8001/ws/trace/"

async def show_completed_run(run_id: str):
    """Если run уже завершён — показываем шаги через REST."""
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.get(f"http://localhost:8001/v1/runs/{run_id}")
        data = r.json()
    print(f"\n📋 Run уже завершён, показываем шаги из БД:")
    for step in data.get("steps", []):
        print(f"  ⚙️  [{step['type']}] {step['status']}")
        for tc in step.get("tool_calls", []):
            print(f"    🔧 {tc['tool_name']}({tc['arguments']}) → {tc['result']}")
    print(f"\n📝 Result: {data.get('result')}")

async def run_test():
    print("🚀 Отправляем задачу агенту...")

    idem_key = f"test-{uuid.uuid4()}"   # уникальный ключ каждый раз
    payload = {"instructions": "Search for username @LibSatoshi. If found, calculate its risk score multiplied by 5."}

    async with httpx.AsyncClient(timeout=30) as client:
        response = await client.post(API_URL, json=payload, headers={"Idempotency-Key": idem_key})

        if response.status_code != 200:
            print(f"❌ Ошибка: {response.status_code} {response.text}")
            return

        run_data = response.json()
        run_id = run_data["run_id"]
        print(f"✅ Задача принята! Run ID: {run_id}")
        print(f"   Статус: {run_data['status']}")

    # Если уже завершён — другая ветка
    if run_data["status"] in ("completed", "failed", "cancelled"):
        await show_completed_run(run_id)
        return

    print("-" * 50)
    print("📡 Подключаемся к WebSocket для live trace...")

    ws_url = WS_URL + run_id
    try:
        async with websockets.connect(ws_url) as ws:
            print(f"✅ WebSocket подключён\n")
            while True:
                try:
                    msg = await asyncio.wait_for(ws.recv(), timeout=120)
                    event = json.loads(msg)
                    ev_type = event.get("event", "?")

                    if ev_type == "ping":
                        continue
                    elif ev_type == "run_started":
                        print(f"▶️  Run started")
                    elif ev_type == "step_started":
                        d = event["data"]
                        print(f"  ⚙️  Step [{d.get('type','?')}] started")
                    elif ev_type == "step_finished":
                        d = event["data"]
                        print(f"  ✅ Step finished — {d.get('finish_reason','?')}")
                    elif ev_type == "tool_called":
                        d = event["data"]
                        print(f"  🔧 Tool: {d.get('tool')}({d.get('args')})")
                    elif ev_type == "tool_result":
                        d = event["data"]
                        print(f"  📦 Result: {d.get('result')}")
                    elif ev_type == "run_finished":
                        d = event["data"]
                        print(f"\n{'='*50}")
                        if d.get("status") == "completed":
                            print(f"🎉 COMPLETED!")
                            print(f"📝 Result:\n{d.get('result')}")
                        else:
                            print(f"❌ FAILED: {d.get('error')}")
                        print(f"{'='*50}")
                        break
                    else:
                        print(f"  📌 {ev_type}: {event.get('data')}")

                except asyncio.TimeoutError:
                    print("⏳ Timeout 120s — проверяем статус через REST...")
                    await show_completed_run(run_id)
                    break
    except Exception as e:
        print(f"❌ WebSocket error: {e}")

if __name__ == "__main__":
    asyncio.run(run_test())
