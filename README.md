# 🤖 Agent Orchestrator

> Production-grade AI workflow engine with real-time execution tracing.  
> Demonstrates senior-level backend architecture: async queues, state machines, idempotency, WebSocket streaming.

---

## ✨ Features

| Feature | Details |
|---|---|
| **Run state machine** | `pending → running → completed / failed / cancelled` |
| **Tool system** | `http_request`, `calculator`, `file_search` — pluggable |
| **Live trace** | WebSocket stream of every step in real time (like LangSmith) |
| **Idempotency** | Same key = same Run, no duplicates |
| **At-least-once delivery** | ARQ retries failed jobs up to 3× |
| **Async queue** | API returns instantly, worker executes in background |
| **Persistence** | Runs, Steps, ToolCalls, Artifacts stored in Postgres |
| **Cancellation** | `POST /v1/runs/{id}/cancel` |

---

## 🏗️ Architecture

```
┌─────────────┐   POST /v1/runs    ┌──────────────────┐
│   Client    │ ────────────────▶  │  FastAPI API     │
│             │ ◀────────────────  │  (port 8001)     │
│             │  run_id + status   └────────┬─────────┘
│             │                             │ enqueue_job()
│             │  ws://…/ws/trace/{id}       ▼
│  Live Trace │ ◀══════════════════ ┌──────────────────┐
│  (events)   │   step events       │   ARQ Worker     │
└─────────────┘                     └────────┬─────────┘
                                             │
                      ┌──────────────────────┤
                      ▼                      ▼
             ┌─────────────────┐   ┌─────────────────┐
             │   PostgreSQL    │   │      Redis      │
             │  Runs / Steps   │   │  Queue + PubSub │
             │  ToolCalls      │   │  (trace events) │
             │  Artifacts      │   └─────────────────┘
             └─────────────────┘
```

---

## 🔄 Run State Machine

```mermaid
stateDiagram-v2
    [*] --> pending : POST /v1/runs

    pending --> running   : worker picks up job
    pending --> cancelled : POST /cancel

    running --> running   : tool_call loop (max 10 iter)
    running --> completed : LLM finish_reason = stop
    running --> failed    : exception / max iterations
    running --> cancelled : cancellation requested

    completed --> [*]
    failed    --> [*]
    cancelled --> [*]
```

---

## 🔧 Tool System

Each tool is a plain Python function registered in `app/tools/__init__.py`.  
The LLM decides which tools to call via **function calling** and results are fed back into the conversation until `finish_reason = stop`.

| Tool | Description |
|---|---|
| `calculator` | Safe math expression evaluator (`2 * (3 + 4)`) |
| `http_request` | HTTP GET/POST to any URL |
| `file_search` | Glob file search on the filesystem |

---

## 📡 Live Trace — WebSocket Events

Connect to `ws://host:8001/ws/trace/{run_id}`:

```json
{"event": "run_started",   "data": {"status": "running"}}
{"event": "step_started",  "data": {"type": "llm_call"}}
{"event": "tool_called",   "data": {"tool": "http_request", "args": {"url": "..."}}}
{"event": "tool_result",   "data": {"tool": "http_request", "result": {"status_code": 200}}}
{"event": "step_finished", "data": {"finish_reason": "tool_calls"}}
{"event": "run_finished",  "data": {"status": "completed", "result": "..."}}
```

### Demo output

```
▶️  Run started
  ⚙️  Step [llm_call] started
  ✅ Step finished — tool_calls
  🔧 Tool: http_request({'url': 'https://x.com/LibSatoshi'})
  📦 Result: {'status_code': 301, 'body': 'Moved Permanently...'}
  🔧 Tool: calculator({'expression': '42 * 5'})
  📦 Result: {'result': 210}
  ⚙️  Step [llm_call] started
  ✅ Step finished — stop

==================================================
🎉 COMPLETED!
📝 The risk score for @LibSatoshi is 42. Multiplied by 5 = 210.
==================================================
```

---

## 🚀 Quick Start

**Prerequisites:** Docker, Python 3.12+, Groq or OpenAI API key

```bash
# 1. Clone
git clone https://github.com/your-username/agent-orchestrator
cd agent-orchestrator

# 2. Configure
cp .env.example .env        # add your API key

# 3. Infrastructure
docker-compose up db redis -d

# 4. Dependencies
pip install -r requirements.txt

# 5. API server (terminal 1)
export $(cat .env | xargs)
uvicorn app.main:app --host 0.0.0.0 --port 8001 --reload

# 6. Worker (terminal 2)
export $(cat .env | xargs)
arq app.worker.queue.WorkerSettings

# 7. Run demo (terminal 3)
python test_live_trace.py
```

---

## 📋 API Reference

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/v1/runs` | Create a new Run |
| `GET` | `/v1/runs/{id}` | Get Run + all Steps |
| `POST` | `/v1/runs/{id}/cancel` | Cancel a Run |
| `WS` | `/ws/trace/{id}` | Real-time event stream |
| `GET` | `/health` | Health check |

```bash
# Create a run
curl -X POST http://localhost:8001/v1/runs \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: run-001" \
  -d '{"instructions": "What is 1234 * 5678?"}'

# Check status
curl http://localhost:8001/v1/runs/{run_id}
```

---

## 🛠️ Stack

| Layer | Technology |
|---|---|
| API | FastAPI + Uvicorn |
| Queue | ARQ (asyncio + Redis) |
| Database | PostgreSQL + SQLAlchemy 2.0 (async) |
| Cache / PubSub | Redis |
| LLM | Groq (`llama-3.3-70b-versatile`) via OpenAI-compatible API |
| Tracing | WebSocket + Redis Pub/Sub |

---

## 📁 Project Structure

```
agent-orchestrator/
├── app/
│   ├── main.py          # FastAPI entrypoint
│   ├── config.py        # Settings (env vars)
│   ├── schemas.py       # Pydantic I/O models
│   ├── db/
│   │   ├── models.py    # Run, Step, ToolCall, Artifact
│   │   └── session.py   # Async engine + session
│   ├── api/
│   │   ├── runs.py      # REST endpoints
│   │   └── ws.py        # WebSocket /ws/trace/{id}
│   ├── worker/
│   │   ├── tasks.py     # execute_run — state machine
│   │   └── queue.py     # ARQ WorkerSettings
│   └── tools/
│       ├── calculator.py
│       ├── http_request.py
│       └── file_search.py
├── test_live_trace.py   # End-to-end demo
├── docker-compose.yml
└── requirements.txt
```

---

## ⚙️ Guarantees

- **At-least-once execution** — ARQ retries failed jobs up to 3 times with backoff
- **Idempotency** — send the same `Idempotency-Key` header, get the same `run_id`
- **No lost traces** — all events stored in Postgres; WebSocket replays on reconnect
