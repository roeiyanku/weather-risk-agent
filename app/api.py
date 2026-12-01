"""Step 5: the web API the chat page talks to.

Endpoints:
  GET  /        the chat page (app/static/index.html)
  GET  /health  quick check that the server is up
  GET  /hubs    every hub's score, highest first (straight from scoring.py, no AI): the page's sidebar
  POST /chat    {"session_id": "...", "message": "..."}  ->  the agent's structured answer

Each browser tab sends its own session_id, so each tab keeps its own conversation (in memory).
If the ACCESS_CODE environment variable is set, every /chat call must send it in the
X-Access-Code header. This stops strangers with the URL from spending the API budget.

Run locally:  python -m uvicorn app.api:app --reload     then open http://localhost:8000
"""
import os
from collections import OrderedDict
from pathlib import Path

import anthropic
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app import scoring
from app.agent import Agent

MAX_SESSIONS = 200  # oldest conversations are dropped beyond this

app = FastAPI(title="Weather Risk Intelligence Agent")
sessions = OrderedDict()  # session_id -> Agent
_client = None


def get_client():
    """One shared Claude client, created on first use (so the server starts even without credentials)."""
    global _client
    if _client is None:
        _client = anthropic.Anthropic()
    return _client


def get_agent(session_id):
    if session_id not in sessions:
        sessions[session_id] = Agent(get_client())
        if len(sessions) > MAX_SESSIONS:
            sessions.popitem(last=False)
    sessions.move_to_end(session_id)
    return sessions[session_id]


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


@app.post("/chat")
def chat(request: ChatRequest, x_access_code: str = Header(default="")):
    required = os.environ.get("ACCESS_CODE")
    if required and x_access_code != required:
        raise HTTPException(status_code=401, detail="Wrong or missing access code.")
    try:
        answer = get_agent(request.session_id).ask(request.message)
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
