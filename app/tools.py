"""
重构后的工具集
使用统一配置 (config.py) 和高级 RAG 检索器 (rag/retriever.py)。
"""
import os
import json
import uuid
import numpy as np
import matplotlib
matplotlib.use('Agg')  # 非交互式后端，避免线程问题
import matplotlib.pyplot as plt

from langchain_core.tools import tool
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import JsonOutputParser, StrOutputParser
from langchain_community.utilities import SerpAPIWrapper

from app.core import config
from rag.retriever import HybridRetriever

# 全局检索器（延迟初始化）
_retriever = None


def get_retriever() -> HybridRetriever:
    """获取全局混合检索器实例"""
    global _retriever
    if _retriever is None:
        client = config.get_qdrant_client()
        embeddings = config.get_embeddings()
        _retriever = HybridRetriever(
            qdrant_client=client,
            collection_name=config.QDRANT_COLLECTION,
            embeddings=embeddings,
            top_k=10,
        )
    return _retriever


def refresh_retriever():
    """新增文档后刷新检索器的 BM25 索引"""
    retriever = get_retriever()
    retriever.refresh_bm25_index()


# =============== 工具定义 ===============

@tool
def search(query: str):
    """只有需要了解到实时信息或不知道的事情的时候才会使用这个工具"""
    serp = SerpAPIWrapper()
    result = serp.run(query)
    return result


def _get_local_knowledge_logic(query: str):
    """内部函数：使用混合检索器搜索本地知识库"""
    retriever = get_retriever()
    results = retriever.retrieve(query, use_parent_child=True)
    return results


def _search_and_generate_logic(topic: str):
    """内部函数：联网生成面试题"""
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
    llm = config.get_llm(temperature=0.1)
    chain = prompt | llm | JsonOutputParser()
    try:
        result_json = chain.invoke({"topic": topic, "context": search_result})
        return f"【来源：互联网实时生成】\n{json.dumps(result_json, ensure_ascii=False, indent=2)}"
    except Exception as e:
        return f"题目生成错误: {e}"


@tool
def smart_ask_question(topic: str):
    """
    【出题专用工具】用于获取技术面试题目。
    逻辑：该工具会自动优先使用 BM25+向量混合检索搜索本地知识库。
    只有当本地知识库完全没有相关内容时，程序才会自动联网生成高难度题目。
    你不需要做选择，直接调用此工具即可。
    """
    print(f"--- 正在尝试从本地获取题目（混合检索）：{topic} ---")

    # 步骤A：混合检索（BM25 + 向量）
    local_docs = _get_local_knowledge_logic(topic)

    # 步骤B：判断本地是否有货
    if local_docs and len(local_docs) > 0:
        content = "\n".join([
            f"本地题库参考 {i + 1}: {doc.page_content}"
            for i, doc in enumerate(local_docs[:5])  # 最多展示 5 条
        ])
        print("--- 命中本地知识库（混合检索） ---")
        return f"【来源：本地知识库 | 混合检索】\n{content}"
    else:
        print("--- 本地无匹配，触发联网 ---")
        return _search_and_generate_logic(topic)


@tool
def analyze_code_snippet(code: str, language: str = "python"):
    """
    当候选人提交代码片段时，使用此工具进行代码审查。
    它可以分析代码的逻辑错误、时间复杂度、安全隐患，并给出优化建议。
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
        - "security_issues": (list) 安全隐患
        - "suggestion": (str) 简短的优化建议
        - "score": (int) 1-10 评分
        """
    )
    llm = config.get_llm(temperature=0.1)
    chain = prompt | llm | JsonOutputParser()

    try:
        result = chain.invoke({"code": code, "language": language})
        return json.dumps(result, ensure_ascii=False, indent=2)
    except Exception as e:
        return f"代码分析失败: {str(e)}"


@tool
def generate_assessment_chart(scores_json: str):
    """
    多模态输出工具：生成候选人能力评估雷达图。
    当面试进行到总结阶段，或者需要向候选人展示其技能维度的强弱时调用。

    输入参数 scores_json 必须是一个 JSON 字符串，例如：
    '{"Python基础": 80, "系统设计": 60, "算法": 70, "沟通能力": 90, "项目经验": 85}'

    返回：生成的图片文件路径。
    """
    try:
        data = json.loads(scores_json)
        labels = list(data.keys())
        stats = list(data.values())

        # 闭合雷达图
        stats_closed = np.concatenate((stats, [stats[0]]))
        angles = np.linspace(0, 2 * np.pi, len(labels), endpoint=False)
        angles_closed = np.concatenate((angles, [angles[0]]))

        fig, ax = plt.subplots(figsize=(8, 8), subplot_kw=dict(polar=True))

        # 设置中文字体
        plt.rcParams['font.sans-serif'] = ['SimHei', 'Arial Unicode MS', 'DejaVu Sans']
        plt.rcParams['axes.unicode_minus'] = False

        # 更现代的配色
        ax.fill(angles_closed, stats_closed, color='#6366f1', alpha=0.15)
        ax.plot(angles_closed, stats_closed, color='#6366f1', linewidth=2.5)
        ax.scatter(angles, stats, color='#6366f1', s=60, zorder=5)

        # 添加数值标签
        for angle, stat, label in zip(angles, stats, labels):
            ax.annotate(
                f'{stat}',
                xy=(angle, stat),
                xytext=(0, 12),
                textcoords='offset points',
                ha='center',
                fontsize=11,
                fontweight='bold',
                color='#6366f1',
            )

        ax.set_xticks(angles)
        ax.set_xticklabels(labels, fontsize=12)
        ax.set_ylim(0, 100)
        ax.set_title("候选人能力评估模型", va='bottom', fontsize=16, fontweight='bold', pad=20)
        ax.grid(True, alpha=0.3)

        # 保存
        filename = f"chart_{uuid.uuid4().hex[:8]}.png"
        filepath = os.path.join(str(config.STATIC_IMAGE_DIR), filename)
        plt.savefig(filepath, dpi=150, bbox_inches='tight', transparent=True)
        plt.close()

        abs_path = os.path.abspath(filepath)
        return f"||IMAGE_GENERATED: {abs_path}||"

    except Exception as e:
        return f"图表生成失败: {e}。请直接文字描述评估结果。"


# =============== 工具列表 ===============

ALL_TOOLS = [
    smart_ask_question,
    analyze_code_snippet,
    generate_assessment_chart,
    search,
]
