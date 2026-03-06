# 🎯 智能面试官 v2.0

> AI 驱动的高压技术面试模拟器 — 代号"黑脸"

基于 LangChain Agent + RAG 混合检索 + MCP 协议，模拟一场严厉的技术面试。支持简历深挖、知识库出题、代码审查和能力雷达图评估。

![Python](https://img.shields.io/badge/Python-3.10+-blue?logo=python)
![FastAPI](https://img.shields.io/badge/FastAPI-0.104+-green?logo=fastapi)
![LangChain](https://img.shields.io/badge/LangChain-0.3+-orange)
![License](https://img.shields.io/badge/License-MIT-yellow)

---

## ✨ 核心特性

| 特性 | 说明 |
|------|------|
| 🧠 **AI 面试官** | 基于 LangChain Agent，自动出题 → 判卷 → 追问，模拟真实高压面试 |
| 🔍 **混合检索 RAG** | BM25 关键词 + 向量语义双路检索，RRF 融合排序，父子文档索引 |
| 🔌 **MCP 协议** | 标准 Model Context Protocol 服务端，可被 Claude Desktop / Cursor 等直接调用 |
| ⚡ **Skills 系统** | 文件夹式技能模块，自动发现加载，运行时增删，注入 Agent Prompt |
| 🎨 **Web UI** | 暗黑主题单页面，实时对话 + 简历上传 + 知识库管理 + 技能管理 |
| 📊 **能力评估** | 自动生成候选人能力雷达图 |
| 🎤 **TTS 语音** | 面试官回复自动合成语音（SiliconFlow CosyVoice） |

---

## 📁 项目结构

```
智能面试/
├── .env                      # 环境变量（API Key、模型配置）
├── config.py                 # 统一配置管理 + 工厂方法
├── server.py                 # FastAPI 主服务（Web UI + REST API）
├── tools.py                  # LangChain 工具集
├── mcp_server.py             # MCP Server（SSE 传输）
├── requirements.txt          # 依赖清单
│
├── rag/                      # 高级 RAG 模块
│   ├── document_parser.py    #   统一文档解析 + 父子文档切分
│   ├── retriever.py          #   BM25 + 向量混合检索器 (RRF)
│   └── indexer.py            #   文档入库管道
│
├── skills/                   # 技能模块
│   ├── loader.py             #   自动发现与加载器
│   ├── interview_basics/     #   面试深度追问策略
│   ├── code_review/          #   代码审查标准
│   └── system_design/        #   系统设计评估框架
│
└── static/                   # 前端
    ├── index.html            #   主页面
    ├── css/style.css          #   暗黑主题样式
    └── js/app.js             #   前端逻辑
```

---

## 🚀 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 配置环境变量

编辑 `.env` 文件，填入你的 API Key：

```env
LLM_API_KEY=你的SiliconFlow API Key
LLM_API_BASE=https://api.siliconflow.cn/v1
LLM_MODEL=Qwen/Qwen2.5-32B-Instruct
LLM_MODEL_FAST=Qwen/Qwen2.5-7B-Instruct
```

### 3. 启动 Redis

```bash
# Windows (WSL 或 Redis for Windows)
redis-server

# macOS
brew services start redis
```

### 4. 启动服务

```bash
# 主服务（Web UI + API）
python server.py
# 访问 http://localhost:8000

# （可选）MCP 服务
python mcp_server.py
# SSE 端点: http://localhost:8001/sse
```

---

## 🔌 API 接口

| 方法 | 路径 | 说明 |
|------|------|------|
| `GET` | `/` | Web UI 页面 |
| `GET` | `/api/health` | 健康检查 |
| `POST` | `/api/chat?query=...&session_id=...` | 对话 |
| `WS` | `/ws/chat` | WebSocket 对话 |
| `POST` | `/api/resume/upload` | 上传简历 (PDF/Word/TXT) |
| `POST` | `/api/knowledge/upload` | 上传知识文档 |
| `POST` | `/api/knowledge/url?url=...` | 从 URL 导入知识 |
| `GET` | `/api/knowledge/list` | 查看知识库 |
| `GET` | `/api/skills` | 列出技能模块 |
| `POST` | `/api/skills` | 添加技能 |
| `DELETE` | `/api/skills/{name}` | 删除技能 |
| `PUT` | `/api/skills/{name}/toggle` | 启用/禁用技能 |

---

## 🧩 MCP 集成

本项目实现了标准 [Model Context Protocol](https://modelcontextprotocol.io/) 服务端，可被任何 MCP 兼容客户端调用。

**暴露的工具：**

- `smart_ask_question` — 智能出面试题（本地优先，联网兜底）
- `search_knowledge_base` — 混合检索知识库
- `analyze_code` — 代码审查
- `add_knowledge_url` — 从 URL 导入知识

**Claude Desktop 配置示例：**

```json
{
  "mcpServers": {
    "interview-assistant": {
      "url": "http://localhost:8001/sse"
    }
  }
}
```

---

## ⚡ Skills 系统

在 `skills/` 目录下创建子文件夹，包含 `SKILL.md` 即可自动加载：

```
skills/
└── my_custom_skill/
    └── SKILL.md
```

**SKILL.md 格式：**

```markdown
---
name: 技能名称
description: 技能描述
---

这里是技能内容，会被注入到面试官的 System Prompt 中...
```

---

## 🏗️ 技术架构

```
┌─────────────┐     ┌──────────────┐     ┌─────────────┐
│   Web UI    │────▶│  FastAPI     │────▶│  LangChain  │
│  (暗黑主题)  │     │  Server      │     │  Agent      │
└─────────────┘     └──────┬───────┘     └──────┬──────┘
                           │                     │
                    ┌──────▼───────┐      ┌──────▼──────┐
                    │    Redis     │      │   Tools     │
                    │  (会话记忆)   │      │ (出题/审码)  │
                    └──────────────┘      └──────┬──────┘
                                                 │
┌─────────────┐     ┌──────────────┐      ┌──────▼──────┐
│ MCP Server  │     │   Skills     │      │  Hybrid RAG │
│ (SSE 传输)   │     │  (文件夹加载) │      │ BM25+Vector │
└─────────────┘     └──────────────┘      └──────┬──────┘
                                                 │
                                          ┌──────▼──────┐
                                          │   Qdrant    │
                                          │ (向量数据库)  │
                                          └─────────────┘
```

---

## 📋 面试流程

1. **施压开场** — 冷淡地要求自我介绍
2. **简历深挖** — 针对项目经历追问细节，考察技术深度
3. **手撕代码** — 出算法题或场景设计题
4. **抗压测试** — 质疑职业规划和团队协作
5. **冷淡总结** — 生成能力评估雷达图，"等通知吧"

---

## 📄 License

MIT
