"""Step 5: the web API the chat page talks to.

Endpoints:
  GET  /        the chat page (app/static/index.html)
  GET  /health  quick check that the server is up
  GET  /hubs    every hub's score, highest first (straight from scoring.py, no AI): the page's sidebar
  GET  /about   which data the scores use and when it was last refreshed
  POST /chat    {"session_id": "...", "message": "..."}  ->  the agent's structured answer

Each browser tab sends its own session_id, so each tab keeps its own conversation (in memory).
Requests for the same session are answered one at a time, so a double send can't corrupt its history.
If the ACCESS_CODE environment variable is set, every /chat call must send it in the
X-Access-Code header. Each client address may also ask at most RATE_LIMIT questions per hour,
which protects the API budget of the public demo.

Run locally:  python -m uvicorn app.api:app --reload     then open http://localhost:8000
"""
import os
import threading
import time
from collections import OrderedDict, defaultdict, deque
from contextlib import asynccontextmanager
from pathlib import Path

import anthropic
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app import scoring
from app.agent import Agent

MAX_SESSIONS = 200  # oldest conversations are dropped beyond this
RATE_LIMIT = 30     # questions per client address...
RATE_WINDOW = 3600  # ...per hour (seconds)

@asynccontextmanager
async def lifespan(app):
    scoring.score_all()  # fill the ranking cache at startup, so the first page load is instant
    yield


app = FastAPI(title="Weather Risk Intelligence Agent", lifespan=lifespan)
sessions = OrderedDict()  # session_id -> Agent (each with its own .lock)
_sessions_lock = threading.Lock()
_recent_questions = defaultdict(deque)  # client address -> times of its recent questions
_client = None


def get_client():
    """One shared Claude client, created on first use (so the server starts even without credentials)."""
    global _client
    if _client is None:
        _client = anthropic.Anthropic()
    return _client


def get_agent(session_id):
    with _sessions_lock:  # FastAPI runs requests in parallel threads
        if session_id not in sessions:
            agent = Agent(get_client())
            agent.lock = threading.Lock()  # one question at a time per conversation
            sessions[session_id] = agent
            if len(sessions) > MAX_SESSIONS:
                sessions.popitem(last=False)
        sessions.move_to_end(session_id)
        return sessions[session_id]


def client_address(http_request):
    """The caller's address: the first X-Forwarded-For entry behind Render's proxy, else the socket."""
    forwarded = http_request.headers.get("x-forwarded-for", "")
    return forwarded.split(",")[0].strip() or (http_request.client.host if http_request.client else "unknown")


def within_rate_limit(address):
    """True if this address has asked fewer than RATE_LIMIT questions in the last RATE_WINDOW seconds."""
    now = time.monotonic()
    with _sessions_lock:
        recent = _recent_questions[address]
        while recent and now - recent[0] > RATE_WINDOW:
            recent.popleft()
        if len(recent) >= RATE_LIMIT:
            return False
        recent.append(now)
        return True


class ChatRequest(BaseModel):
    session_id: str = Field(min_length=1, max_length=100)
    message: str = Field(min_length=1, max_length=2000)


@app.get("/")
def chat_page():
    return FileResponse(Path(__file__).with_name("static") / "index.html")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/hubs")
def hubs():
    labels = {e["key"]: e["label"] for e in scoring.EVENTS}
    return [{"hub_id": h["hub_id"], "name": h["name"], "region": h["region"],
             "total_disruption_days": h["total_disruption_days"],
             "main_driver": labels[h["main_driver"]]} for h in scoring.score_all()]


@app.get("/about")
def about():
    return scoring.data_info()


@app.post("/chat")
def chat(request: ChatRequest, http_request: Request, x_access_code: str = Header(default="")):
    required = os.environ.get("ACCESS_CODE")
    if required and x_access_code != required:
        raise HTTPException(status_code=401, detail="Wrong or missing access code.")
    if not within_rate_limit(client_address(http_request)):
        raise HTTPException(status_code=429, detail="Too many questions from this address in the last hour. "
                                                    "Please try again later.")
    try:
        agent = get_agent(request.session_id)
        with agent.lock:
            answer = agent.ask(request.message)
    except anthropic.AnthropicError as e:
        body = getattr(e, "body", None)  # the API's own error, e.g. "Your credit balance is too low..."
        reason = (body.get("error", {}).get("message") if isinstance(body, dict) else None) \
            or getattr(e, "message", "") or e.__class__.__name__
        raise HTTPException(status_code=502, detail=f"The AI service failed: {reason}")
    except TypeError as e:  # the SDK raises this when no Claude credentials are set
        if "authentication" not in str(e):
            raise
        raise HTTPException(status_code=503, detail="The server has no Claude credentials configured.")
    # The page only needs which tools ran, not their full results.
    answer["tool_calls"] = [{"tool": c["tool"], "input": c["input"], "is_error": c["is_error"]}
                            for c in answer["tool_calls"]]
    return answer
