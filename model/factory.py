from langchain_community.chat_models.tongyi import ChatTongyi
from langchain_community.embeddings import DashScopeEmbeddings

from utils.config_handler import rag_conf

# 对话模型：负责最终答案生成
chat_model = ChatTongyi(model=rag_conf["chat_model_name"])

# 向量模型：负责把知识切片转向量，供 Chroma 检索
embed_model = DashScopeEmbeddings(model=rag_conf["embedding_model_name"])
