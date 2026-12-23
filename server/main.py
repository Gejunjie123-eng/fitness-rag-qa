import json
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from memory.history import get_chat_history
from rag.Rag import get_rag
from server.schemas import ChatRequest
from service.chat_service import get_chat_service
from utils.config_handler import chroma_conf
from utils.logger_handler import logger
from utils.path_tools import get_abs_path

WEB_DIR = get_abs_path("web")
ALLOWED_SUFFIXES = tuple(f".{item}" for item in chroma_conf.get("allow_knowledge_file_type", ["txt"]))


@asynccontextmanager
async def lifespan(app: FastAPI):
    get_rag()
    logger.info("[服务] 健身知识问答系统启动完成（Chroma + LCEL chain）")
    yield


app = FastAPI(title="健身知识问答系统", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/static", StaticFiles(directory=WEB_DIR), name="static")


def _data_files() -> list[dict]:
    data_dir = get_abs_path(chroma_conf["data_path"])
    if not os.path.isdir(data_dir):
        return []
    return [
        {"name": name, "size": os.path.getsize(os.path.join(data_dir, name))}
        for name in sorted(os.listdir(data_dir))
        if os.path.isfile(os.path.join(data_dir, name)) and name.lower().endswith(ALLOWED_SUFFIXES)
    ]


@app.get("/", include_in_schema=False)
def index_page():
    return FileResponse(
        os.path.join(WEB_DIR, "index.html"),
        headers={"Cache-Control": "no-store"},
    )


@app.get("/api/health")
def health():
    try:
        chunks = get_rag().vectors.vectors._collection.count()
        return {
            "status": "ok",
            "mode": "chroma-chain",
            "documents": len(_data_files()),
            "chunks": int(chunks),
        }
    except Exception as exc:
        logger.error(f"[健康检查] 向量库不可用: {exc}")
        raise HTTPException(status_code=503, detail=f"向量库不可用: {exc}") from exc


@app.get("/api/knowledge/documents")
def list_documents():
    files = _data_files()
    return {"statistics": {"documents": len(files)}, "documents": files}


@app.get("/api/chat/history")
def chat_history(session_id: str = "default"):
    history = get_chat_history(session_id)
    return {"session_id": history.session_id, "messages": history.as_dicts()}


@app.delete("/api/chat/history")
def clear_chat_history(session_id: str = "default"):
    get_chat_history(session_id).clear()
    return {"ok": True, "session_id": session_id}


@app.post("/api/chat/stream")
def chat_stream(payload: ChatRequest):
    def event_stream():
        for event in get_chat_service().stream_answer(payload.question, payload.session_id):
            yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
