import re
import sqlite3
from contextlib import closing
from datetime import datetime
from typing import Sequence

from langchain_core.chat_history import BaseChatMessageHistory
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage

from utils.path_tools import get_abs_path

DEFAULT_DB_PATH = get_abs_path("data/chat_history.db")
DEFAULT_MAX_MESSAGES = 20

_ROLE_TO_CLASS = {"user": HumanMessage, "assistant": AIMessage, "system": SystemMessage}
_CLASS_TO_ROLE = {HumanMessage: "user", AIMessage: "assistant", SystemMessage: "system"}
_SESSION_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def normalize_session_id(session_id: str | None) -> str:
    """限制会话 ID 字符集，避免异常输入写入库。"""
    session_id = (session_id or "").strip()
    return session_id if _SESSION_RE.match(session_id) else "default"


class SQLiteChatMessageHistory(BaseChatMessageHistory):
    """基于 SQLite 的长期会话记忆，实现 LangChain 的 BaseChatMessageHistory 接口。"""

    def __init__(
        self,
        session_id: str,
        db_path: str = DEFAULT_DB_PATH,
        max_messages: int = DEFAULT_MAX_MESSAGES,
    ):
        self.session_id = normalize_session_id(session_id)
        self.db_path = db_path
        self.max_messages = max_messages
        self._ensure_table()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=5)
        conn.row_factory = sqlite3.Row
        return conn

    def _ensure_table(self) -> None:
        with closing(self._connect()) as conn, conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS chat_message (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            # 创建索引
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_chat_message_session ON chat_message(session_id, id)"
            )

    @property
    def messages(self) -> list[BaseMessage]:
        with closing(self._connect()) as conn, conn:
            rows = conn.execute(
                """
                SELECT role, content FROM (
                    SELECT id, role, content FROM chat_message
                    WHERE session_id = ?
                    ORDER BY id DESC
                    LIMIT ?
                ) ORDER BY id ASC
                """,
                (self.session_id, self.max_messages),
            ).fetchall()

        history: list[BaseMessage] = []
        for row in rows:
            message_class = _ROLE_TO_CLASS.get(row["role"])
            if message_class:
                history.append(message_class(content=row["content"]))
        return history


#没用到
    def add_messages(self, messages: Sequence[BaseMessage]) -> None:
        rows = []
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        for message in messages:
            role = _CLASS_TO_ROLE.get(type(message))
            if not role:
                role = "user" if message.type == "human" else "assistant"
            content = message.content if isinstance(message.content, str) else str(message.content)
            rows.append((self.session_id, role, content, now))

        if not rows:
            return
        with closing(self._connect()) as conn, conn:
            conn.executemany(
                "INSERT INTO chat_message (session_id, role, content, created_at) VALUES (?, ?, ?, ?)",
                rows,
            )

    def clear(self) -> None:
        with closing(self._connect()) as conn, conn:
            conn.execute("DELETE FROM chat_message WHERE session_id = ?", (self.session_id,))

    def as_dicts(self) -> list[dict]:
        """给前端返回的可序列化结构。"""
        return [
            {"role": _CLASS_TO_ROLE.get(type(message), "assistant"), "content": message.content}
            for message in self.messages
        ]


def get_chat_history(session_id: str | None) -> SQLiteChatMessageHistory:
    return SQLiteChatMessageHistory(normalize_session_id(session_id))
