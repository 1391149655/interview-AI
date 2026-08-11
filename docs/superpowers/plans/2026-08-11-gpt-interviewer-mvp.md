# GPT 自适应面试 MVP Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 将当前固定问题的 `InterviewService` 升级为“自我介绍驱动、GPT 动态追问、规则可降级”的真实面试 MVP。

**Architecture:** 新增可注入的 `InterviewModel`，它将服务端裁剪后的面试上下文转换成受校验的 `InterviewerDecision`。`InterviewService` 保有简历事实、会话状态、追问预算、规则评估和报告；模型失败时继续使用现有确定性问题。现有 API 请求与响应字段不变。

**Tech Stack:** Python 3.11, FastAPI, LangChain OpenAI, Pydantic, Redis, pytest, Docker Compose.

---

## File structure

| 文件 | 职责 |
| --- | --- |
| `app/interview_model.py` | LLM 决策契约、输入上下文、OpenAI 适配器和结构校验。 |
| `tests/application/test_interview_model.py` | 适配器的成功、无效输出和调用失败测试。 |
| `app/application/interview_service.py` | 自我介绍状态、动态问题编排、规则降级、报告合并。 |
| `tests/application/test_interview_service.py` | 面试主链路与降级回归测试。 |
| `server.py` | 将生产 OpenAI 适配器注入既有服务，不改变 API 契约。 |
| `tests/test_chat_api.py` | `/api/chat` 响应字段兼容测试。 |

## Task 1: 建立结构化面试模型端口

**Files:**
- Create: `app/interview_model.py`
- Create: `tests/application/test_interview_model.py`

- [ ] **Step 1: 写失败测试，定义期望接口**

```python
from app.interview_model import OpenAIInterviewModel


def test_model_returns_validated_decision_from_json_response():
    model = OpenAIInterviewModel(
        invoke=lambda _: '''{"feedback":"指标没有量化", "next_question":"优化前后的 P99 分别是多少？", "topic":"project", "follow_up":true, "gaps":[{"gap_type":"missing_metric", "answer_excerpt":"我优化了性能", "reason":"没有基线", "severity":"medium", "hint":"补充 P99"}], "confidence":0.8}'''
    )

    decision = model.decide(resume_facts=["负责订单接口"], summary="", question="介绍项目", answer="我优化了性能", followup_count=0)

    assert decision.next_question == "优化前后的 P99 分别是多少？"
    assert decision.gaps[0].gap_type == "missing_metric"


def test_model_rejects_invalid_json_response():
    model = OpenAIInterviewModel(invoke=lambda _: "不是 JSON")
    assert model.decide([], "", "介绍项目", "回答", 0) is None
```

- [ ] **Step 2: 运行并确认失败**

Run: `python -m pytest tests/application/test_interview_model.py -q`

Expected: FAIL，因为 `app.interview_model` 不存在。

- [ ] **Step 3: 最小实现模型端口**

在 `app/interview_model.py` 定义：

```python
@dataclass
class DecisionGap:
    gap_type: str
    answer_excerpt: str
    reason: str
    severity: str
    hint: str


@dataclass
class InterviewerDecision:
    feedback: str
    next_question: str
    topic: str
    follow_up: bool
    gaps: list[DecisionGap]
    confidence: float


class OpenAIInterviewModel:
    def __init__(self, invoke: Callable[[str], str]): ...
    def decide(self, resume_facts, summary, question, answer, followup_count) -> InterviewerDecision | None: ...
```

Prompt 必须要求模型只返回 JSON，且约束：不把简历外的信息说成事实、每次只问一个具体问题、问题不能重复当前问题。解析失败返回 `None`，不抛出原始模型错误。

- [ ] **Step 4: 验证通过**

Run: `python -m pytest tests/application/test_interview_model.py -q`

Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git add app/interview_model.py tests/application/test_interview_model.py
git commit -m "feat: add structured interview model adapter"
```

## Task 2: 接入自我介绍与动态下一问

**Files:**
- Modify: `app/application/interview_service.py`
- Modify: `tests/application/test_interview_service.py`

- [ ] **Step 1: 写失败测试**

```python
def test_first_turn_invites_self_introduction(service_with_resume):
    response = service_with_resume.handle("s-1", "开始面试")
    assert "自我介绍" in response.text


def test_self_introduction_uses_model_for_the_next_question(service_with_resume, fake_interview_model):
    service_with_resume._interviewer_model = fake_interview_model
    service_with_resume.handle("s-1", "开始面试")

    response = service_with_resume.handle(
        "s-1", "我负责订单系统，优化过 Redis 缓存和接口性能。"
    )

    assert response.text == "你提到 Redis 缓存，请说明缓存一致性如何处理？"
    assert response.stage == "project"
```

- [ ] **Step 2: 运行并确认失败**

Run: `python -m pytest tests/application/test_interview_service.py -q`

Expected: FAIL，因为首轮仍是固定项目概述且服务没有模型依赖。

- [ ] **Step 3: 最小实现状态转换**

给 `InterviewService.__init__` 增加可选 `interviewer_model`。首轮只创建 session 并返回固定自我介绍邀请。第二轮把自我介绍保存为摘要，调用 `interviewer_model.decide`，用 `decision.next_question` 更新 `state.current_question`，用 `decision.feedback` 作为返回文本前缀。模型缺失时保留现有项目问题作为下一问。

不得改变 `InterviewResponse` 字段；`report_items` 继续返回列表。

- [ ] **Step 4: 验证通过**

Run: `python -m pytest tests/application/test_interview_service.py -q`

Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git add app/application/interview_service.py tests/application/test_interview_service.py
git commit -m "feat: drive interview opening from self introduction"
```

## Task 3: 合并模型缺口与规则降级

**Files:**
- Modify: `app/application/interview_service.py`
- Modify: `tests/application/test_interview_service.py`

- [ ] **Step 1: 写失败测试**

```python
def test_model_gap_is_exposed_as_report_item(service_with_resume, fake_interview_model):
    service_with_resume._interviewer_model = fake_interview_model.with_gap("missing_metric")
    service_with_resume.handle("s-1", "开始面试")
    response = service_with_resume.handle("s-1", "我优化了性能")

    assert any(item["gap_type"] == "missing_metric" for item in response.report_items)


def test_model_failure_falls_back_without_breaking_session(service_with_resume):
    service_with_resume._interviewer_model = None
    service_with_resume.handle("s-1", "开始面试")
    response = service_with_resume.handle("s-1", "我负责订单系统")

    assert response.text
    assert response.stage == "project"
```

- [ ] **Step 2: 运行并确认失败**

Run: `python -m pytest tests/application/test_interview_service.py -q`

Expected: FAIL，因为模型缺口没有转为 `report_items`。

- [ ] **Step 3: 最小实现合并与降级**

将 `InterviewerDecision.gaps` 映射为既有报告字典：`gap_type`、`answer_excerpt`、`gap_reason`、`severity`、`hint`、`confidence`。规则评估始终运行；模型无决策、输出越界或建议追问次数超限时，使用当前规则追问，并保留规则报告。

- [ ] **Step 4: 验证通过**

Run: `python -m pytest tests/application/test_interview_service.py -q`

Expected: PASS。

- [ ] **Step 5: 提交**

```bash
git add app/application/interview_service.py tests/application/test_interview_service.py
git commit -m "feat: merge model feedback with harness fallback"
```

## Task 4: 注入生产 OpenAI 调用并锁定 API 契约

**Files:**
- Modify: `server.py`
- Create: `tests/test_chat_api.py`

- [ ] **Step 1: 写失败生产注入测试**

```python
def test_build_interview_service_injects_model_when_api_key_is_configured(monkeypatch):
    import server

    monkeypatch.setattr(server.config, "OPENAI_API_KEY", "test-key")
    service = server.build_interview_service(lambda _: "简历")

    assert service._interviewer_model is not None
```

- [ ] **Step 2: 运行并确认失败**

Run: `python -m pytest tests/test_chat_api.py -q`

Expected: FAIL，因为 `build_interview_service` 尚不存在。

- [ ] **Step 3: 最小实现生产注入**

在 `server.py` 新增 `build_interview_service(resume_loader)` 工厂：当 `config.OPENAI_API_KEY` 非空时，用 `config.get_llm()` 创建一个只返回文本的 `invoke(prompt)` 闭包，传给 `OpenAIInterviewModel`；为空时传入 `None`。模块级 `interview_service` 通过该工厂创建，启动时禁止发起网络调用。保持 `/api/chat` 和 `/ws/chat` 响应字段不变。

- [ ] **Step 4: 验证通过**

Run: `python -m pytest tests/test_chat_api.py -q && python -m pytest -q`

Expected: 全部 PASS。

- [ ] **Step 5: 提交**

```bash
git add server.py tests/test_chat_api.py
git commit -m "feat: inject OpenAI interviewer into chat service"
```

## Task 5: 容器级验收与文档同步

**Files:**
- Modify: `README.md`
- Modify: `docker-compose.yml`

- [ ] **Step 1: 写可执行验收清单**

在 README 增加以下验收路径：复制 `.env.example`、填写 `OPENAI_API_KEY`、`docker compose up --build -d`、上传简历、发送“开始面试”、确认收到自我介绍邀请、发送自我介绍、确认下一题引用介绍中的项目或技术。

- [ ] **Step 2: 配置模型调用超时**

在 `docker-compose.yml` 为 app 增加 `OPENAI_TIMEOUT_SECONDS: ${OPENAI_TIMEOUT_SECONDS:-20}`；运行时适配器读取该值作为 LLM 调用超时上限。不得将 API Key 写入镜像或日志。

- [ ] **Step 3: 验证静态配置**

Run: `python -c "import yaml; yaml.safe_load(open('docker-compose.yml', encoding='utf-8'))"`

Expected: 无输出，退出码 0。

- [ ] **Step 4: 容器验收**

Run: `docker compose up --build -d && curl -f http://localhost:8000/api/health`

Expected: 返回 `status=online`；若 Qdrant 镜像尚未可用，使用现有核心 `app + redis` 部署方式验证，并记录知识库功能处于禁用状态。

- [ ] **Step 5: 提交**

```bash
git add README.md docker-compose.yml
git commit -m "docs: document GPT interviewer local verification"
```

## Final verification

- [ ] `python -m pytest -q`
- [ ] `python -m compileall -q app server.py`
- [ ] `docker compose config`
- [ ] 使用真实 `.env` 的 OpenAI Key 完成一次“上传简历 → 自我介绍 → 动态下一问”手工验收；输出只记录成功/失败与延迟，不打印 Key 或简历正文。
