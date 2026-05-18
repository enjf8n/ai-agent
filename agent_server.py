"""FastAPI server for NeuroAgent — the universal AI agent interface.

Endpoints
=========
GET  /api/agent/status   – provider info, tools list, config status
POST /api/agent/chat     – submit a task; streams events via SSE
GET  /api/agent/history  – conversation history
POST /api/agent/clear    – clear conversation memory
POST /api/agent/config   – update provider/model on the fly
GET  /api/agent/files    – list workspace files
GET  /api/agent/file     – read a workspace file
"""

from __future__ import annotations

import asyncio
import json
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from agent.core import Agent, AgentEvent
from agent.memory import ConversationMemory
from agent.providers.ollama_provider import OllamaProvider
from agent.providers.openrouter_provider import OpenRouterProvider
from agent.tools.code_runner import CodeRunnerTool
from agent.tools.file_manager import FileManagerTool
from agent.tools.osint.dns_lookup import DnsLookupTool
from agent.tools.osint.ip_lookup import IpLookupTool
from agent.tools.osint.username_search import UsernameSearchTool
from agent.tools.osint.whois_lookup import WhoisLookupTool
from agent.tools.registry import ToolRegistry
from agent.tools.shell_exec import ShellExecTool
from agent.tools.web_reader import WebReaderTool
from agent.tools.web_search import WebSearchTool
from config import AgentConfig, load_config

load_dotenv()

STATIC_DIR = Path(__file__).parent / "static_agent"


class ChatRequest(BaseModel):
    message: str


class ConfigUpdate(BaseModel):
    provider: str | None = None
    model: str | None = None
    api_key: str | None = None
    ollama_url: str | None = None


def _build_registry(cfg: AgentConfig) -> ToolRegistry:
    """Create and populate the tool registry."""
    reg = ToolRegistry()
    reg.register(WebSearchTool())
    reg.register(WebReaderTool())
    reg.register(ShellExecTool(allowed_commands=cfg.allowed_shell_commands))
    reg.register(FileManagerTool(workspace_dir=cfg.workspace_dir))
    reg.register(CodeRunnerTool(workspace_dir=cfg.workspace_dir))
    reg.register(WhoisLookupTool())
    reg.register(DnsLookupTool())
    reg.register(IpLookupTool())
    reg.register(UsernameSearchTool())
    return reg


def _build_provider(cfg: AgentConfig):
    """Instantiate the active LLM provider."""
    if cfg.provider == "ollama":
        return OllamaProvider(base_url=cfg.ollama_base_url, model=cfg.ollama_model)
    return OpenRouterProvider(
        api_key=cfg.openrouter_api_key or "MISSING",
        model=cfg.openrouter_model,
        base_url=cfg.openrouter_base_url,
    )


@asynccontextmanager
async def lifespan(app: FastAPI):
    cfg = load_config()
    app.state.config = cfg
    app.state.registry = _build_registry(cfg)
    app.state.memory = ConversationMemory()
    app.state.provider = _build_provider(cfg)
    app.state.agent = Agent(
        provider=app.state.provider,
        registry=app.state.registry,
        memory=app.state.memory,
        max_iterations=cfg.max_iterations,
    )
    app.state.lock = asyncio.Lock()
    app.state.busy = False

    workspace = Path(cfg.workspace_dir)
    workspace.mkdir(parents=True, exist_ok=True)

    yield


app = FastAPI(title="NeuroAgent", version="1.0.0", lifespan=lifespan)


@app.get("/api/agent/status")
async def get_status() -> dict[str, Any]:
    cfg: AgentConfig = app.state.config
    registry: ToolRegistry = app.state.registry
    tools = [
        {"name": t.name, "description": t.description}
        for t in registry.all_tools()
    ]
    return {
        "provider": cfg.provider,
        "model": (
            cfg.ollama_model if cfg.provider == "ollama" else cfg.openrouter_model
        ),
        "api_configured": cfg.is_api_configured,
        "tools": tools,
        "busy": app.state.busy,
        "workspace": cfg.workspace_dir,
    }


async def _stream_agent_events(request: Request, user_msg: str):
    """Run the agent and yield SSE events."""
    agent: Agent = app.state.agent
    app.state.busy = True

    try:
        async for event in agent.run(user_msg):
            if await request.is_disconnected():
                return

            payload = json.dumps(
                {"kind": event.kind, **event.data},
                ensure_ascii=False,
                default=str,
            )
            yield f"event: {event.kind}\ndata: {payload}\n\n".encode()

        # Signal completion
        yield b"event: done\ndata: {}\n\n"
    except Exception as exc:
        err = json.dumps({"kind": "error", "message": str(exc)}, ensure_ascii=False)
        yield f"event: error\ndata: {err}\n\n".encode()
    finally:
        app.state.busy = False


@app.post("/api/agent/chat")
async def post_chat(req: ChatRequest, request: Request) -> StreamingResponse:
    if not req.message.strip():
        raise HTTPException(status_code=400, detail="Empty message")

    async with app.state.lock:
        if app.state.busy:
            raise HTTPException(status_code=409, detail="Agent is busy with another task")

    return StreamingResponse(
        _stream_agent_events(request, req.message.strip()),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )


@app.get("/api/agent/history")
async def get_history() -> dict[str, Any]:
    memory: ConversationMemory = app.state.memory
    return {"history": memory.to_dict_list()}


@app.post("/api/agent/clear")
async def clear_history() -> dict[str, str]:
    memory: ConversationMemory = app.state.memory
    memory.clear()
    return {"status": "ok", "message": "History cleared"}


@app.post("/api/agent/config")
async def update_config(req: ConfigUpdate) -> dict[str, Any]:
    cfg: AgentConfig = app.state.config

    if req.provider:
        cfg.provider = req.provider
    if req.model:
        if cfg.provider == "ollama":
            cfg.ollama_model = req.model
        else:
            cfg.openrouter_model = req.model
    if req.api_key:
        cfg.openrouter_api_key = req.api_key
    if req.ollama_url:
        cfg.ollama_base_url = req.ollama_url

    app.state.provider = _build_provider(cfg)
    app.state.agent = Agent(
        provider=app.state.provider,
        registry=app.state.registry,
        memory=app.state.memory,
        max_iterations=cfg.max_iterations,
    )

    return {
        "status": "ok",
        "provider": cfg.provider,
        "model": cfg.ollama_model if cfg.provider == "ollama" else cfg.openrouter_model,
    }


@app.get("/api/agent/files")
async def list_files(path: str = "") -> dict[str, Any]:
    cfg: AgentConfig = app.state.config
    workspace = Path(cfg.workspace_dir).resolve()
    target = (workspace / path).resolve()

    if not str(target).startswith(str(workspace)):
        raise HTTPException(status_code=400, detail="Path outside workspace")
    if not target.exists():
        return {"files": [], "path": path}

    entries = []
    for item in sorted(target.iterdir()):
        entries.append({
            "name": item.name,
            "is_dir": item.is_dir(),
            "size": item.stat().st_size if item.is_file() else 0,
            "path": str(item.relative_to(workspace)),
        })
    return {"files": entries, "path": path}


@app.get("/api/agent/file")
async def read_file(path: str) -> dict[str, Any]:
    cfg: AgentConfig = app.state.config
    workspace = Path(cfg.workspace_dir).resolve()
    target = (workspace / path).resolve()

    if not str(target).startswith(str(workspace)):
        raise HTTPException(status_code=400, detail="Path outside workspace")
    if not target.is_file():
        raise HTTPException(status_code=404, detail="File not found")

    content = target.read_text(encoding="utf-8", errors="replace")
    return {"path": path, "name": target.name, "content": content}


# Static files last
if STATIC_DIR.is_dir():
    app.mount("/", StaticFiles(directory=str(STATIC_DIR), html=True), name="static")


if __name__ == "__main__":
    import uvicorn

    cfg = load_config()
    uvicorn.run(
        "agent_server:app",
        host=cfg.host,
        port=cfg.port,
        reload=bool(os.getenv("RELOAD", "")),
    )
