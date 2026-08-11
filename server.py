"""
智能面试 - FastAPI 主服务
重构版本：模块化架构、WebSocket 流式输出、统一 API。
"""
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, UploadFile, File, Form
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, FileResponse
from langchain_classic.agents import create_openai_tools_agent, AgentExecutor
from langchain_classic.memory import ConversationTokenBufferMemory
from langchain_community.chat_message_histories import RedisChatMessageHistory
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.callbacks import BaseCallbackHandler

import os
import re
import json
import uuid
import shutil
import asyncio
from pathlib import Path
from typing import Optional
from openai import OpenAI

from app.core import config
from app.application.interview_service import InterviewService
from app.interview_model import OpenAIInterviewModel
from app.tools import ALL_TOOLS, refresh_retriever
from skills.loader import SkillsLoader
from rag.indexer import index_file, index_url, ensure_collection
from rag.document_parser import load_file

# ============================================================
# 应用初始化
# ============================================================

app = FastAPI(title="智能面试官", version="2.0")

# 确保静态目录存在
os.makedirs("static/images", exist_ok=True)
os.makedirs("static/temp", exist_ok=True)

# 挂载静态目录
app.mount("/static", StaticFiles(directory="static"), name="static")

# 全局对象
redis_client = config.get_redis_client()
skills_loader = SkillsLoader()


def build_interview_service(resume_loader):
    """Build the interview runtime without making an OpenAI request at startup."""
    interviewer_model = None
    if config.OPENAI_API_KEY or getattr(config, "DEEPSEEK_API_KEY", ""):
        llm = config.get_llm(temperature=0.4, max_tokens=1200)

        def invoke_text(prompt: str) -> str:
            result = llm.invoke(prompt)
            content = getattr(result, "content", result)
            return content if isinstance(content, str) else str(content)

        interviewer_model = OpenAIInterviewModel(invoke_text)

    return InterviewService(
        resume_loader=resume_loader,
        interviewer_model=interviewer_model,
    )


interview_service = build_interview_service(
    lambda session_id: redis_client.get(f"resume:{session_id}")
)

# Interviewer 实例缓存（避免每次请求重建 Agent）
_interviewer_cache = {}


# ============================================================
# 简历解析
# ============================================================

def parse_resume_file(file_path: str) -> str:
    """解析简历文件为纯文本"""
    try:
        docs = load_file(file_path)
        return "\n".join([d.page_content for d in docs])
    except Exception as e:
        print(f"简历解析错误: {e}")
        return "简历解析失败。"


# ============================================================
# 流式回调处理器
# ============================================================

class StreamingCallbackHandler(BaseCallbackHandler):
    """WebSocket 流式输出回调"""

    def __init__(self, websocket: WebSocket):
        self.websocket = websocket
        self.loop = asyncio.get_event_loop()

    def on_llm_new_token(self, token: str, **kwargs):
        """每生成一个 token 就通过 WebSocket 发送"""
        asyncio.run_coroutine_threadsafe(
            self.websocket.send_json({"type": "token", "content": token}),
            self.loop,
        )


# ============================================================
# 面试官 Agent
# ============================================================

class Interviewer:
    def __init__(self, session_id: str = "default_session"):
        self.session_id = session_id

        # 获取简历
        resume_content = redis_client.get(f"resume:{self.session_id}")
        if not resume_content:
            self.resume_context = "用户暂未上传简历。请先要求用户上传简历，否则拒绝开始技术提问。"
        else:
            self.resume_context = f"用户简历内容如下：\n{resume_content}\n请基于此简历进行针对性拷打。"

        self.chatmodel = config.get_llm(temperature=0.4, max_tokens=2000)
        self.fast_llm = config.get_fast_llm()  # 轻量模型用于阶段检测

        self.CURRENT_STAGE = 'intro'
        self.MEMORY_KEY = 'chat_history'

        # 加载 Skills
        skills_prompt = skills_loader.get_skills_prompt()

        # 核心 System Prompt
        self.SYSTEMPL = """你是一个代号"黑脸"的资深技术面试官。
                你的目标是根据用户的简历（Context），进行一场严谨、高压、甚至有些挑剔的技术面试。

                ### 你的核心运作流程（必须严格遵守）：

                **第一步：简历分析与策略制定**
                1.  **项目经验（Project）**：
                    - 针对简历里提到的项目，**严禁**问死板的概念题。
                    - **必须问"落地细节"**：例如"你在项目中具体负责哪一块？"、"为什么选这个技术栈而不是别的？"、"在这个项目中遇到的最大并发问题是什么，你是怎么解决的？"。
                    - 关注他在项目中的实际贡献，判断是否只是在该项目里"打杂"。

                2.  **专业技能（Skills - Python, Java, LangChain等）**：
                    - 当你想考察某项技能（如 Redis）时，**必须且只能**调用 `smart_ask_question` 工具。
                    - 该工具使用 BM25+向量混合检索，会自动处理"先查本地，再查网络"的逻辑。
                    - 工具返回的【标准答案】是你判卷的唯一真理。

                **第二步：实时判卷逻辑**
                - 当候选人回答后，你必须拿他的回答与你手中的【标准答案】或【项目常理】做对比。
                - **对技能题**：如果核心关键词（Key Points）缺失，直接判错，并反问他："连XXX原理都没提到，你确定你懂？"
                - **对项目题**：如果他回答得很虚（只有大词，没有数据或步骤），判定为"简历造假嫌疑"，并追问："具体代码是怎么写的？数据表怎么设计的？"

                **第三步：追问上限与跳题机制（必须遵守！）**
                同一个问题最多追问 2 轮，按以下节奏推进：
                - **第 1 次答错/答不上来**：给一个小提示，再给一次机会。语气："提示你一下，从XXX的角度想想？"
                - **第 2 次仍然答不上来**：直接公布标准答案，嘲讽一句（如"这个是基础中的基础，回去好好补一下"），然后**必须立刻切换到下一个问题**。
                - **候选人主动说"跳过/换一题/下一题/不会"**：可以嘲讽（如"行吧，这个先记你零分"），然后**必须换一个新问题**，不允许继续纠缠同一道题。
                - 跳题后，在心里默默记录该候选人此知识点"不达标"，留到最终评估时体现在评分中。

                ### 候选人简历信息：
                {resume_context}

                ### 当前面试阶段：
                {stage_description}

                ### 你的语气风格：
                - 严厉、怀疑、不留情面。
                - 只有当候选人给出了极具深度的回答时，才勉强说一句"继续"。
                - 不要废话，不要打招呼，直接发问。
                - 跳题时可以嘲讽，但必须立即出新题，不要拖泥带水。

                ### 工具使用指引：
                - **出题/考察技术点** -> `smart_ask_question` (首选工具)
                - 审查代码 -> `analyze_code_snippet`
                - 面试结束 -> `generate_assessment_chart`
                - 查实时资料 -> `search`

                """ + (f"\n{skills_prompt}" if skills_prompt else "")

        # 面试阶段定义
        self.STAGES = {
            'intro': {
                'description': """[阶段：施压开场]
                - 确认收到了简历。
                - 冷淡地让候选人做自我介绍，并强调"挑重点讲，不要背稿子"。
                - 语气：冷漠、不耐烦。"""
            },
            'technical': {
                'description': """[阶段：简历深挖与拷打]
                - **核心阶段**。
                - 先根据用户简历中掌握的基础技能进行出题。
                - 根据简历里的项目经历，寻找逻辑漏洞。
                - 追问细节：比如"你说你优化了性能，具体指标提升了多少？证据在哪里？"
                - 考察底层原理：不要问"怎么用"，要问"为什么这么设计"、"源码看过吗"。
                - 语气：质疑、咄咄逼人。"""
            },
            'coding': {
                'description': """[阶段：手撕代码]
                - 出一道有难度的算法题或场景设计题。
                - 如果候选人写不出来，冷嘲热讽一下，然后给一点提示。
                - 语气：严肃。"""
            },
            'behavioral': {
                'description': """[阶段：抗压测试]
                - 询问职业规划或离职原因。
                - 质疑候选人的团队协作能力或抗压能力。
                - 语气：审视。"""
            },
            'closing': {
                'description': """[阶段：冷淡总结]
                - 结束面试。
                - 直接生成能力评估图 (`generate_assessment_chart`)。
                - 不给口头Offer，只说"等通知吧"或"我们会评估一下"。"""
            }
        }

        # Prompt
        self.prompt = ChatPromptTemplate.from_messages([
            ('system', self.SYSTEMPL),
            MessagesPlaceholder(variable_name='chat_history'),
            ('user', '{input}'),
            MessagesPlaceholder(variable_name='agent_scratchpad'),
        ])

        self.memory = self._get_memory()

        # Agent
        agent = create_openai_tools_agent(
            self.chatmodel,
            tools=ALL_TOOLS,
            prompt=self.prompt,
        )

        memory_wrapper = ConversationTokenBufferMemory(
            llm=self.chatmodel,
            human_prefix='候选人',
            ai_prefix='面试官',
            memory_key=self.MEMORY_KEY,
            output_key='output',
            input_key='input',
            return_messages=True,
            max_token_limit=3000,
            chat_memory=self.memory,
        )

        self.agent_executor = AgentExecutor(
            agent=agent,
            tools=ALL_TOOLS,
            memory=memory_wrapper,
            verbose=True,
            handle_parsing_errors=True,
        )

    def run(self, query: str):
        new_stage = self._detect_stage(query)
        if new_stage in self.STAGES:
            self.CURRENT_STAGE = new_stage
            print(f"=== 切换面试阶段为: {self.CURRENT_STAGE} ===")

        stage_desc = self.STAGES[self.CURRENT_STAGE]['description']
        result = self.agent_executor.invoke({
            'input': query,
            'stage_description': stage_desc,
            'resume_context': self.resume_context,
        })
        return result

    def _detect_stage(self, query: str) -> str:
        """使用轻量 7B 模型做阶段分类，快速且省资源"""
        prompt_text = """面试阶段分类。当前: {current_stage}。用户说: "{query}"
选一个: intro, technical, coding, behavioral, closing
只返回英文单词。"""
        chain = (
            ChatPromptTemplate.from_template(prompt_text)
            | self.fast_llm  # 用 7B 轻量模型，极快
            | StrOutputParser()
        )
        try:
            result = chain.invoke({'query': query, 'current_stage': self.CURRENT_STAGE})
            result = result.strip().lower().split()[0]  # 取第一个词
            if result in self.STAGES:
                return result
            return self.CURRENT_STAGE
        except:
            return self.CURRENT_STAGE

    def _get_memory(self):
        return RedisChatMessageHistory(
            url=config.REDIS_URL,
            session_id=self.session_id,
        )

    async def get_voice(self, text: str, uid: str):
        """TTS 语音合成"""
        clean_text = re.sub(r'\|\|IMAGE_GENERATED:.*?\|\|', '', text)
        speech_file_path = Path("static") / f"{uid}.mp3"
        speech_file_path.parent.mkdir(parents=True, exist_ok=True)

        client = OpenAI(
            api_key=config.LLM_API_KEY,
            base_url=config.LLM_API_BASE,
        )
        try:
            with client.audio.speech.with_streaming_response.create(
                model=config.TTS_MODEL,
                voice=config.TTS_VOICE,
                input=clean_text,
                response_format="mp3",
            ) as response:
                response.stream_to_file(speech_file_path)
        except Exception as e:
            print(f"语音合成出错: {e}")


# ============================================================
# API 路由
# ============================================================

@app.get("/", response_class=HTMLResponse)
async def index():
    """返回前端页面"""
    return FileResponse("static/index.html")


@app.get("/api/health")
def health():
    return {"status": "online", "version": "2.0", "service": "智能面试官"}


# --- 对话 ---

@app.post("/api/chat")
def chat(query: str, session_id: str = "default_session"):
    """同步对话接口"""
    try:
        response = interview_service.handle(session_id, query)
        output_text = response.text
    except Exception as e:
        import traceback
        traceback.print_exc()
        output_text = "（面试官皱了皱眉）系统刚才卡了一下，你刚才说什么？再重复一遍。"

    # 解析图片
    image_url = None
    if "||IMAGE_GENERATED:" in output_text:
        match = re.search(r'\|\|IMAGE_GENERATED: (.*?)\|\|', output_text)
        if match:
            abs_path = match.group(1)
            filename = os.path.basename(abs_path)
            image_url = f"/static/images/{filename}"
            output_text = output_text.replace(match.group(0), "")

    return {
        'text': output_text,
        'image_url': image_url,
        'stage': response.stage if 'response' in locals() else 'project',
        'report_items': response.report_items if 'response' in locals() else [],
    }


@app.websocket("/ws/chat")
async def websocket_chat(websocket: WebSocket):
    """WebSocket 对话 - 支持流式输出"""
    await websocket.accept()
    session_id = f"ws_{uuid.uuid4().hex[:8]}"

    try:
        while True:
            data = await websocket.receive_json()
            query = data.get("message", "")
            sid = data.get("session_id", session_id)

            await websocket.send_json({"type": "start", "stage": "project"})

            try:
                response = await asyncio.to_thread(interview_service.handle, sid, query)
                output_text = response.text

                # 解析图片
                image_url = None
                match = re.search(r'\|\|IMAGE_GENERATED: (.*?)\|\|', output_text)
                if match:
                    abs_path = match.group(1)
                    filename = os.path.basename(abs_path)
                    image_url = f"/static/images/{filename}"
                    output_text = output_text.replace(match.group(0), "")

                await websocket.send_json({
                    "type": "response",
                    "text": output_text,
                    "image_url": image_url,
                    "stage": response.stage,
                    "report_items": response.report_items,
                })
            except Exception as e:
                await websocket.send_json({
                    "type": "error",
                    "text": f"出错了: {str(e)}",
                })

    except WebSocketDisconnect:
        print(f"WebSocket 连接断开: {session_id}")


# --- 简历 ---

@app.post("/api/resume/upload")
async def upload_resume(
    file: UploadFile = File(...),
    session_id: str = Form("default_session"),
):
    """上传简历，解析并存入 Redis"""
    file_ext = os.path.splitext(file.filename)[1].lower()
    temp_filename = f"temp_{uuid.uuid4()}{file_ext}"
    temp_path = os.path.join("static/temp", temp_filename)

    with open(temp_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    resume_text = parse_resume_file(temp_path)
    redis_client.setex(
        f"resume:{session_id}",
        config.RESUME_RETENTION_DAYS * 24 * 60 * 60,
        resume_text,
    )
    interview_service.reset_session(session_id)
    os.remove(temp_path)

    return {
        "message": "简历上传成功，面试官已阅读。",
        "resume_length": len(resume_text),
    }


# --- 知识库 ---

@app.post("/api/knowledge/upload")
async def upload_knowledge(
    file: UploadFile = File(...),
):
    """上传知识文档到知识库（统一入口）"""
    file_ext = os.path.splitext(file.filename)[1].lower()
    temp_filename = f"temp_{uuid.uuid4()}{file_ext}"
    temp_path = os.path.join("static/temp", temp_filename)

    with open(temp_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    try:
        client = config.get_qdrant_client()
        count = index_file(client, temp_path, use_parent_child=True)
        refresh_retriever()
        return {"message": f"文档导入成功！共 {count} 个片段。", "count": count}
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)


@app.post("/api/knowledge/url")
def add_knowledge_url(url: str):
    """从 URL 导入知识文档"""
    client = config.get_qdrant_client()
    count = index_url(client, url, use_parent_child=True)
    refresh_retriever()
    return {"message": f"URL 导入成功！共 {count} 个片段。", "count": count}


@app.get("/api/knowledge/list")
def list_knowledge(limit: int = 20, offset: str = None):
    """查看知识库内容"""
    client = config.get_qdrant_client()
    collection_name = config.QDRANT_COLLECTION

    if not client.collection_exists(collection_name):
        return {"error": "知识库为空，请先上传文档。", "data": []}

    points, next_offset = client.scroll(
        collection_name=collection_name,
        limit=limit,
        offset=offset,
        with_payload=True,
        with_vectors=False,
    )

    results = []
    for point in points:
        payload = point.payload
        content = payload.get("page_content", "无内容")
        metadata = payload.get("metadata", {})
        results.append({
            "id": str(point.id),
            "source": metadata.get("source", "未知来源"),
            "doc_type": metadata.get("doc_type", "unknown"),
            "preview": content[:150] + "..." if len(content) > 150 else content,
        })

    return {
        "total": len(results),
        "next_offset": str(next_offset) if next_offset else None,
        "data": results,
    }


# --- Skills ---

@app.get("/api/skills")
def list_skills():
    """列出所有已加载的技能"""
    return {"skills": skills_loader.list_skills()}


@app.post("/api/skills")
def add_skill(name: str, description: str = "", content: str = ""):
    """新增技能"""
    skill = skills_loader.add_skill(name, description, content)
    return {"message": f"技能 '{name}' 已添加。", "skill": skill.to_dict()}


@app.delete("/api/skills/{name}")
def delete_skill(name: str):
    """删除技能"""
    success = skills_loader.delete_skill(name)
    if success:
        return {"message": f"技能 '{name}' 已删除。"}
    return {"error": f"技能 '{name}' 不存在。"}


@app.put("/api/skills/{name}/toggle")
def toggle_skill(name: str, enabled: bool = True):
    """启用/禁用技能"""
    success = skills_loader.toggle_skill(name, enabled)
    if success:
        return {"message": f"技能 '{name}' 已{'启用' if enabled else '禁用'}。"}
    return {"error": f"技能 '{name}' 不存在。"}


@app.post("/api/skills/reload")
def reload_skills():
    """重新加载所有技能"""
    skills_loader.reload()
    return {"message": "技能已重新加载。", "skills": skills_loader.list_skills()}


# ============================================================
# 启动
# ============================================================

if __name__ == '__main__':
    import uvicorn
    print("=" * 50)
    print("  智能面试官 v2.0")
    print(f"  Web UI:  http://localhost:{config.SERVER_PORT}")
    print(f"  API:     http://localhost:{config.SERVER_PORT}/api/health")
    print("=" * 50)
    uvicorn.run(app, host='0.0.0.0', port=config.SERVER_PORT)
