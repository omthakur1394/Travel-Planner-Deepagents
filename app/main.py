import json
import os
from datetime import date

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from langchain_core.messages import AIMessageChunk
from langgraph.checkpoint.mongodb import MongoDBSaver
from pydantic import BaseModel
from pymongo import MongoClient
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from app.agents.supervisor import build_supervisor
from app.cache import get_cached_plan, set_cached_plan

MONGODB_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
MONGODB_DB = os.getenv("MONGODB_DB", "travel_planner")

client = MongoClient(MONGODB_URI)
checkpointer = MongoDBSaver(client, db_name=MONGODB_DB)
supervisor = build_supervisor(checkpointer=checkpointer)


class PlanRequest(BaseModel):
    message: str
    thread_id: str


limiter = Limiter(key_func=get_remote_address)
app = FastAPI()
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.post("/plan")
@limiter.limit("3/minute")
async def plan(request: Request, req: PlanRequest):
    config = {"configurable": {"thread_id": req.thread_id}}
    is_first_turn = checkpointer.get_tuple(config) is None

    if is_first_turn:
        cached = await get_cached_plan(req.message)
        if cached:
            async def cached_stream():
                yield f"data: {json.dumps({'content': cached})}\n\n"
                yield "data: [DONE]\n\n"

            return StreamingResponse(cached_stream(), media_type="text/event-stream")

    async def stream():
        chunks = []
        async for chunk, metadata in supervisor.astream(
            {"messages": [("user", f"Today's date: {date.today()}. {req.message}")]},
            config=config,
            stream_mode="messages",
        ):
            if isinstance(chunk, AIMessageChunk) and chunk.content:
                chunks.append(chunk.content)
                yield f"data: {json.dumps({'content': chunk.content})}\n\n"
        if is_first_turn and chunks:
            await set_cached_plan(req.message, "".join(chunks))
        yield "data: [DONE]\n\n"

    return StreamingResponse(stream(), media_type="text/event-stream")
