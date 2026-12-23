from pathlib import Path

from memory.history import get_chat_history
from rag.Rag import get_rag
from utils.logger_handler import logger

MAX_QUESTION_LENGTH = 1000
HISTORY_WINDOW = 10  # 带给模型的历史消息条数（约 5 轮对话）


def _snippet(text: str, limit: int = 40) -> str:
    text = " ".join((text or "").split())
    return text if len(text) <= limit else text[:limit] + "…"


def _source_name(metadata: dict) -> str:
    source = str(metadata.get("source") or "")
    return Path(source).name if source else "知识库"


class ChatService:
    def stream_answer(self, question: str, session_id: str = "default"):
        question = (question or "").strip()[:MAX_QUESTION_LENGTH]
        if not question:
            yield {"type": "error", "message": "请输入问题"}
            return

        history = get_chat_history(session_id)

        try:
            rag = get_rag()
            history_messages = history.messages[-HISTORY_WINDOW:]
            documents, input_dict = rag.prepare(question, history_messages)

            yield {
                "type": "sources",
                "sources": [
                    {
                        "question": _snippet(doc.page_content),
                        "category": Path(str(doc.metadata.get("source") or "")).stem or "知识库",
                        "source": _source_name(doc.metadata),
                        "score": 0,
                    }
                    for doc in documents
                ],
            }

            collected: list[str] = []
            for piece in rag.chain.stream(input_dict):
                text = piece if isinstance(piece, str) else str(piece)
                if text:
                    collected.append(text)
                    yield {"type": "delta", "content": text}

            answer = "".join(collected).strip()
            if answer:
                # 写入长期记忆，下次请求会带上这段上下文
                history.add_user_message(question)
                history.add_ai_message(answer)

            yield {"type": "done", "answer": answer or "抱歉，我暂时无法回答这个问题，请换个问法再试一次。"}
        except Exception as exc:
            logger.exception("[问答] chain 执行失败")
            yield {"type": "error", "message": f"生成回答失败：{exc}"}


_chat_service: ChatService | None = None


def get_chat_service() -> ChatService:
    global _chat_service
    if _chat_service is None:
        _chat_service = ChatService()
    return _chat_service
