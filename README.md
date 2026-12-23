# 健身知识问答系统

基于 **RAG（检索增强生成）** 的健身领域知识问答系统。用户上传或内置健身资料后，系统将文档切分、向量化存入 Chroma，提问时先检索相关片段再交给大模型作答，并以流式方式返回，答案可溯源到具体资料。

## 技术栈

| 层 | 选型 |
|---|---|
| 后端 | FastAPI + Uvicorn |
| RAG 编排 | LangChain LCEL chain |
| 向量库 | Chroma（本地持久化） |
| 大模型 / Embedding | 阿里云百炼 DashScope（qwen-max / text-embedding-v4） |
| 前端 | 原生 HTML + CSS + JS（无需构建） |
| 会话记忆 | 本地 SQLite |

## 功能

- **知识入库**：扫描 `data/` 下的 txt / pdf / csv，按语义切分（chunk 200 / overlap 20），向量化后写入 Chroma，并用 MD5 记录避免重复入库
- **检索问答**：先按问题检索 top-k（默认 3）片段，再拼进提示词由 qwen-max 生成答案
- **流式输出**：SSE 逐字返回，前端实时渲染
- **多轮会话**：按 `session_id` 保存历史，支持查询与清空
- **知识管理**：接口返回已入库文档列表与向量块数量，便于确认知识库状态

## 目录结构

```
├── config/            # agent / chroma / rag / prompts 配置
├── data/              # 知识源文件（txt / pdf / csv）
├── memory/            # 会话历史（SQLite）
├── model/             # 模型工厂
├── prompts/           # 提示词模板
├── rag/               # 检索与向量库封装
├── server/            # FastAPI 应用与请求模型
├── service/           # 问答编排逻辑
├── utils/             # 配置、日志、路径、文件处理
├── web/               # 前端页面
└── run.py             # 启动入口
```

## 快速开始

```bash
# 1. 安装依赖
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt

# 2. 配置密钥（复制模板后填入自己的 key）
copy .env.example .env

# 3. 启动
python run.py
```

启动后访问 http://127.0.0.1:8000 ，首次启动会自动扫描 `data/` 并在 `chroma_db/` 建立向量库。

### 环境变量

| 变量 | 说明 |
|---|---|
| `DASHSCOPE_API_KEY` | 阿里云百炼 API Key，用于对话与向量化 |

## 主要接口

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/health` | 健康检查，返回已入库文档数与向量块数 |
| GET | `/api/knowledge/documents` | 列出已入库文档 |
| POST | `/api/chat/stream` | 流式问答（SSE），参数 `question` / `session_id` |
| GET | `/api/chat/history` | 查询会话历史 |
| DELETE | `/api/chat/history` | 清空会话历史 |

## 说明

- `chroma_db/`、`logs/`、`data/chat_history.db` 属于运行时产物，未纳入版本控制，首次运行自动生成
- 知识库文件放在 `data/` 下即可，支持格式由 `config/chroma.yml` 的 `allow_knowledge_file_type` 控制
