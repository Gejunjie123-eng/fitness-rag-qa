from langchain_core.documents import Document
from langchain_core.messages import BaseMessage
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder

from model.factory import chat_model
from rag.Vector import VectorStore
from utils.path_tools import get_abs_path


class Rag:
    def __init__(self, vector_store: VectorStore):
        self.vectors = vector_store
        self.model = chat_model
        # 系统提示词 + 历史消息占位符 + 当前提问/参考资料
        self.summarize_template = ChatPromptTemplate.from_messages(
            [
                ("system", self.template_text()),
                MessagesPlaceholder(variable_name="history"),#lishi
                ("human", "用户提问：{input}\n\n参考资料：\n{context}"),
            ]
        )
        # 核心 chain：提示词模板 -> 对话模型 -> 字符串输出解析
        self.chain = self.base_chain()
        self.retriever = self.vectors.get_retriever()

    def base_chain(self):
        chain = self.summarize_template | self.model | StrOutputParser()
        return chain

    def template_text(self):
        with open(get_abs_path("prompts/rag_summarize.txt"), "r", encoding="utf-8") as f:
            template = f.read().strip() + "\n"
        return template

    def retriever_dos(self, query: str) -> list[Document]:
        return self.retriever.invoke(query)

    @staticmethod
    def format_context(context_docs: list[Document]) -> str:
        if not context_docs:
            return "（知识库未检索到与问题相关的资料）"
        return "\n".join(
            f"【参考资料{counter}】：{doc.page_content} | 参考元数据：{doc.metadata}"
            for counter, doc in enumerate(context_docs, start=1)
        )

    def prepare(self, query: str, history: list[BaseMessage] | None = None):
        """检索参考资料，并组装 chain 的输入（含历史消息）。"""
        # 检索参考资料
        context_docs = self.retriever_dos(query)
        input_dict = {
            "input": query,
            "context": self.format_context(context_docs),
            "history": history or [],
        }
        return context_docs, input_dict

    def rag_summary(self, query: str) -> str:
        _, input_dict = self.prepare(query)
        return self.chain.invoke(input_dict)


#带历史记录的执行流起点
    def stream_summary(self, query: str, history: list[BaseMessage] | None = None):
        _, input_dict = self.prepare(query, history)
        yield from self.chain.stream(input_dict)


_rag: Rag | None = None


def get_rag() -> Rag:
    global _rag
    if _rag is None:
        _rag = Rag(VectorStore())
    return _rag


if __name__ == "__main__":
    print(get_rag().rag_summary("如何设置椭圆机的运动时长？"))
