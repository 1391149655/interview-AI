"""
MCP (Model Context Protocol) 服务端
将面试官核心功能暴露为 MCP Tools，支持任何 MCP 兼容客户端调用。
"""
import json
import asyncio
from mcp.server import Server
from mcp.server.sse import SseServerTransport
from mcp.types import Tool, TextContent
from starlette.applications import Starlette
from starlette.routing import Route, Mount
from starlette.responses import JSONResponse

from app.core import config
from rag.retriever import HybridRetriever
from rag.indexer import index_url, index_file

# 创建 MCP Server 实例
mcp_server = Server("interview-assistant-mcp")


def _get_retriever():
    client = config.get_qdrant_client()
    embeddings = config.get_embeddings()
    return HybridRetriever(
        qdrant_client=client,
        collection_name=config.QDRANT_COLLECTION,
        embeddings=embeddings,
        top_k=10,
    )


# ========== 注册 MCP Tools ==========

@mcp_server.list_tools()
async def list_tools():
    """声明可用的 MCP 工具"""
    return [
        Tool(
            name="smart_ask_question",
            description="获取技术面试题目。自动优先搜索本地知识库（BM25+向量混合检索），本地无结果时联网生成。",
            inputSchema={
                "type": "object",
                "properties": {
                    "topic": {
                        "type": "string",
                        "description": "要考察的技术主题，如 'Redis 持久化'、'Python GIL'"
                    }
                },
                "required": ["topic"],
            },
        ),
        Tool(
            name="search_knowledge_base",
            description="在面试知识库中搜索相关内容，使用 BM25+向量混合检索。",
            inputSchema={
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "搜索查询内容"
                    },
                    "top_k": {
                        "type": "integer",
                        "description": "返回结果数量，默认 5",
                        "default": 5
                    }
                },
                "required": ["query"],
            },
        ),
        Tool(
            name="analyze_code",
            description="分析代码片段的正确性、复杂度、安全隐患，给出审查报告。",
            inputSchema={
                "type": "object",
                "properties": {
                    "code": {
                        "type": "string",
                        "description": "待审查的代码内容"
                    },
                    "language": {
                        "type": "string",
                        "description": "编程语言，默认 python",
                        "default": "python"
                    }
                },
                "required": ["code"],
            },
        ),
        Tool(
            name="add_knowledge_url",
            description="从 URL 导入知识文档到面试知识库。",
            inputSchema={
                "type": "object",
                "properties": {
                    "url": {
                        "type": "string",
                        "description": "要导入的网页 URL"
                    }
                },
                "required": ["url"],
            },
        ),
    ]


@mcp_server.call_tool()
async def call_tool(name: str, arguments: dict):
    """处理 MCP 工具调用"""

    if name == "smart_ask_question":
        topic = arguments["topic"]
        retriever = _get_retriever()
        docs = retriever.retrieve(topic, use_parent_child=True)

        if docs:
            content = "\n\n".join([
                f"**参考 {i+1}**:\n{doc.page_content}"
                for i, doc in enumerate(docs[:5])
            ])
            return [TextContent(type="text", text=f"【本地知识库 | 混合检索】\n\n{content}")]
        else:
            # 联网生成
            from app.tools import _search_and_generate_logic
            result = _search_and_generate_logic(topic)
            return [TextContent(type="text", text=result)]

    elif name == "search_knowledge_base":
        query = arguments["query"]
        top_k = arguments.get("top_k", 5)
        retriever = _get_retriever()
        retriever.top_k = top_k
        docs = retriever.retrieve(query)

        if not docs:
            return [TextContent(type="text", text="未找到相关内容。")]

        content = "\n\n---\n\n".join([
            f"**结果 {i+1}** (来源: {doc.metadata.get('source', '未知')}):\n{doc.page_content}"
            for i, doc in enumerate(docs)
        ])
        return [TextContent(type="text", text=content)]

    elif name == "analyze_code":
        code = arguments["code"]
        language = arguments.get("language", "python")
        from langchain_core.prompts import ChatPromptTemplate
        from langchain_core.output_parsers import JsonOutputParser

        prompt = ChatPromptTemplate.from_template(
            """你是一个资深代码审查员。请分析以下 {language} 代码。
            代码内容：
            {code}

            请返回 JSON 格式，包含以下字段：
            - "is_correct": (bool)
            - "complexity": (str)
            - "bugs": (list)
            - "security_issues": (list)
            - "suggestion": (str)
            - "score": (int) 1-10
            """
        )
        llm = config.get_llm(temperature=0.1)
        chain = prompt | llm | JsonOutputParser()
        try:
            result = chain.invoke({"code": code, "language": language})
            return [TextContent(type="text", text=json.dumps(result, ensure_ascii=False, indent=2))]
        except Exception as e:
            return [TextContent(type="text", text=f"分析失败: {e}")]

    elif name == "add_knowledge_url":
        url = arguments["url"]
        client = config.get_qdrant_client()
        count = index_url(client, url)
        return [TextContent(type="text", text=f"成功导入 {count} 个文档片段。")]

    else:
        return [TextContent(type="text", text=f"未知工具: {name}")]


# ========== 启动 MCP 服务 ==========

def create_mcp_app():
    """创建 Starlette ASGI 应用，挂载 MCP SSE 传输"""
    sse_transport = SseServerTransport("/messages/")

    async def handle_sse(request):
        async with sse_transport.connect_sse(
            request.scope, request.receive, request._send
        ) as streams:
            await mcp_server.run(
                streams[0], streams[1], mcp_server.create_initialization_options()
            )

    app = Starlette(
        routes=[
            Route("/sse", endpoint=handle_sse),
            Mount("/messages/", app=sse_transport.handle_post_message),
        ],
    )
    return app


if __name__ == "__main__":
    import uvicorn
    app = create_mcp_app()
    print(f"MCP Server 启动于 http://localhost:{config.MCP_PORT}")
    print("SSE 端点: /sse")
    print("消息端点: /messages/")
    uvicorn.run(app, host="0.0.0.0", port=config.MCP_PORT)
