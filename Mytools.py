import os
import requests
import matplotlib.pyplot as plt
import numpy as np
import uuid
from datetime import datetime

# LangChain Imports
from langchain_community.utilities import SerpAPIWrapper
from langchain_openai import OpenAIEmbeddings, ChatOpenAI
from langchain_core.tools import tool
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import JsonOutputParser, StrOutputParser
from langchain_qdrant import QdrantVectorStore
from qdrant_client import QdrantClient

# 全局 Qdrant 客户端
global_client = QdrantClient(path="local_qdrant")

# 图片保存路径
STATIC_IMAGE_DIR = "static/images"
os.makedirs(STATIC_IMAGE_DIR, exist_ok=True)




@tool
def search(query:str):
    '''只有需要了解到实时信息或不知道的事情的时候才会使用这个工具'''
    serp = SerpAPIWrapper()
    result =serp.run(query)
    print('实时搜索结果为：')
    return  result

# Mytools.py 中新增/修改的内容

# 1. 提取 get_interview_knowledge 的核心逻辑为普通函数（去掉 @tool 装饰器供内部调用）
def _get_local_knowledge_logic(query: str):
    doc_store = QdrantVectorStore(
        client=global_client,
        collection_name='interview-knowledge',
        embedding=OpenAIEmbeddings(
            model="BAAI/bge-m3",
            openai_api_key="sk-lrevmuzwivnsomdntfvvatvveiccmevvjibtdlntwqsscwom",
            openai_api_base="https://api.siliconflow.cn/v1",
            check_embedding_ctx_length=False
        ),
    )
    # 稍微放宽一点检索阈值
    retriever = doc_store.as_retriever(search_type='mmr', search_kwargs={"k": 20})
    result = retriever.invoke(query)
    return result


# 2. 提取 search_and_generate 的核心逻辑为普通函数
def _search_and_generate_logic(topic: str):
    print(f"--- [Fallback] 本地未找到，转为联网生成面试题：{topic} ---")
    serp = SerpAPIWrapper()
    search_query = f"{topic} advanced interview questions and answers for senior engineer"
    try:
        search_result = serp.run(search_query)
    except Exception as e:
        return f"搜索失败: {e}"

    prompt = ChatPromptTemplate.from_template(
        """基于以下互联网搜索结果，请为高级工程师候选人设计一道关于 "{topic}" 的高难度面试题。
        搜索结果摘要：{context}
        要求：
        1. 题目必须有深度，考察底层原理或实际场景。
        2. 必须提供标准答案（Reference Answer）。
        3. 必须提供3个关键得分点。
        请以 JSON 格式返回：
        {{
            "question": "题目内容",
            "reference_answer": "标准答案详情...",
            "key_points": ["得分点1", "得分点2", "得分点3"]
        }}
        """
    )
    llm = ChatOpenAI(
        model="Qwen/QwQ-32B",
        temperature=0.1,
        openai_api_key="sk-lrevmuzwivnsomdntfvvatvveiccmevvjibtdlntwqsscwom",
        openai_api_base="https://api.siliconflow.cn/v1",
    )
    chain = prompt | llm | JsonOutputParser()
    try:
        result_json = chain.invoke({"topic": topic, "context": search_result})
        return f"【来源：互联网实时生成】\n{str(result_json)}"
    except Exception as e:
        return f"题目生成错误: {e}"


# 3. 创建这个新的“强制逻辑”工具
@tool
def smart_ask_question(topic: str):
    """
    【出题专用工具】用于获取技术面试题目。
    逻辑：该工具会自动优先检索本地知识库。
    只有当本地知识库完全没有相关内容时，程序才会自动联网生成高难度题目。
    你不需要做选择，直接调用此工具即可。
    """
    print(f"--- 正在尝试从本地获取题目：{topic} ---")

    # 步骤A：先查本地
    local_docs = _get_local_knowledge_logic(topic)

    # 步骤B：判断本地是否有货
    if local_docs and len(local_docs) > 0:
        # 如果找到了，拼接内容返回
        content = "\n".join([f"本地题库参考 {i + 1}: {doc.page_content}" for i, doc in enumerate(local_docs)])
        print("--- 命中本地知识库 ---")
        return f"【来源：本地知识库】\n{content}"
    else:
        # 步骤C：本地没货，强制联网
        print("--- 本地无匹配，触发联网 ---")
        return _search_and_generate_logic(topic)


@tool
def analyze_code_snippet(code: str, language: str = "python"):
    """
    当候选人提交代码片段时，使用此工具进行代码审查。
    它可以分析代码的逻辑错误、时间复杂度，并给出优化建议。
    返回 JSON 格式的评审结果。
    """
    prompt = ChatPromptTemplate.from_template(
        """你是一个资深代码审查员。请分析以下 {language} 代码。
        代码内容：
        {code}

        请返回 JSON 格式，包含以下字段：
        - "is_correct": (bool) 逻辑是否基本正确
        - "complexity": (str) 时间复杂度分析
        - "bugs": (list) 潜在的Bug列表
        - "suggestion": (str) 简短的优化建议
        """
    )
    llm = ChatOpenAI(
        model="Qwen/QwQ-32B",
        temperature=0.1,  # 代码审查需要精确
        openai_api_key="sk-lrevmuzwivnsomdntfvvatvveiccmevvjibtdlntwqsscwom",
        openai_api_base="https://api.siliconflow.cn/v1",
    )
    parser = JsonOutputParser()
    chain = prompt | llm | parser

    try:
        result = chain.invoke({"code": code, "language": language})
        return str(result)
    except Exception as e:
        return f"代码分析失败: {str(e)}"


@tool
def generate_assessment_chart(scores_json: str):
    """
    多模态输出工具：生成候选人能力评估雷达图。
    当面试进行到总结阶段，或者需要向候选人展示其技能维度的强弱时调用。

    输入参数 scores_json 必须是一个 JSON 字符串，例如：
    '{"Python基础": 80, "系统设计": 60, "算法": 70, "沟通能力": 90, "项目经验": 85}'

    返回：生成的图片文件本地路径。
    """
    print(f"开始生成图表，数据: {scores_json}")
    try:
        import json
        data = json.loads(scores_json)

        # 准备数据
        labels = list(data.keys())
        stats = list(data.values())

        # 闭合雷达图
        stats = np.concatenate((stats, [stats[0]]))
        angles = np.linspace(0, 2 * np.pi, len(labels), endpoint=False)
        angles = np.concatenate((angles, [angles[0]]))

        fig, ax = plt.subplots(figsize=(6, 6), subplot_kw=dict(polar=True))

        # 设置中文字体 (为了防止乱码，这里使用简单的通用设置，生产环境可能需要指定字体路径)
        plt.rcParams['font.sans-serif'] = ['SimHei', 'Arial Unicode MS', 'DejaVu Sans']
        plt.rcParams['axes.unicode_minus'] = False

        ax.fill(angles, stats, color='skyblue', alpha=0.25)
        ax.plot(angles, stats, color='blue', linewidth=2)

        ax.set_xticks(angles[:-1])
        ax.set_xticklabels(labels)
        ax.set_title("候选人能力评估模型", va='bottom')

        # 保存图片
        filename = f"chart_{uuid.uuid4().hex[:8]}.png"
        filepath = os.path.join(STATIC_IMAGE_DIR, filename)
        plt.savefig(filepath)
        plt.close()

        # 返回绝对路径
        abs_path = os.path.abspath(filepath)
        print(f"图表已生成: {abs_path}")
        return f"||IMAGE_GENERATED: {abs_path}||"  # 特殊标记方便前端或后端解析

    except Exception as e:
        print(f"图表生成失败: {e}")
        return "图表生成失败，请直接文字描述评估结果。"