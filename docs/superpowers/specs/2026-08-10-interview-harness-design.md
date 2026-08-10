# Interview Harness 设计文档

**日期：** 2026-08-10  
**状态：** 待用户确认后实施

## 1. 产品定位

项目从“AI 面试官”升级为“基于简历证据的技术面试训练与缺口分析系统”。系统服务个人用户，模拟面试官围绕用户简历中的项目和技术经历提问，重点发现两类问题：

1. 项目证据缺口：项目背景、个人贡献、数据指标、实现细节、异常处理和技术取舍没有讲清楚。
2. 技术原理缺口：能够说出概念，但不能解释机制、边界、异常场景和工程实现。

系统不判断用户是否说谎，只判断当前回答提供的证据是否充分。第一轮面试结束后只生成报告，不自动进入第二轮训练。

## 2. 用户流程

```text
上传简历（默认保留 7 天）
  ↓
解析项目、技术关键词和可选 GitHub 链接
  ↓
按简历自动决定面试方向权重
  ↓
固定流程面试：项目概述 → 个人贡献 → 技术实现 → 异常与取舍 → 复盘
  ↓
核心缺口立即追问，次要缺口记录后继续
  ↓
面试结束
  ↓
项目证据缺口报告 + 技术原理缺口报告
```

报告中的每个问题包含：原回答引用、缺口分析、改进提示。默认不直接展示完整参考答案，用户主动展开后才显示。

## 3. 产品边界

### MVP 支持

- 后端开发、算法、Agent/LLM 开发、测试经历的自动识别。
- 只围绕简历中出现的项目和技术经历提问。
- 可选 GitHub 链接；第一阶段只读取公开仓库信息，不执行用户代码。
- 项目深挖和技术原理两条分析线。
- 核心缺口动态判断；核心缺口立即追问，次要缺口延后报告。
- 报告指标：回答质量、技术关键点覆盖率、模拟面试评分和项目证据缺口数量。

### 明确不做

- 不把系统做成通用知识考试。
- 不主动考察简历中没有出现的算法或测试内容。
- 不做自动录用、真实性判定或人格评价。
- 不在 MVP 引入多 Agent。
- 不把 MCP 放入核心执行链路。
- 不优先开发语音、雷达图和自动第二轮训练。

## 4. 总体架构

```text
Web UI / SSE
      ↓
FastAPI API
      ↓
Interview Application Service
      ↓
Agent Harness
  ├─ RunPolicy：步骤、追问、Token、成本、超时
  ├─ ContextBuilder：按节点组装上下文
  ├─ ToolGateway：统一工具调用、校验、重试、审计
  ├─ EventBus：状态和流式事件
  ├─ Checkpoint：中断恢复
  └─ ReportBuilder：缺口报告
      ↓
LangGraph Interview Workflow
  ├─ extract_resume
  ├─ classify_experience
  ├─ ask_project_background
  ├─ ask_personal_contribution
  ├─ ask_technical_implementation
  ├─ ask_failure_and_tradeoff
  ├─ evaluate_answer
  ├─ decide_followup
  └─ build_report
      ↓
PostgreSQL / Redis / Qdrant / OpenTelemetry
```

LangGraph 只负责显式工作流执行和 checkpoint；Harness 负责执行策略、上下文、工具、预算和错误处理，避免把可靠性逻辑写进一个大 Prompt。

## 5. Agent 状态模型

```python
class InterviewState(TypedDict):
    session_id: str
    run_id: str
    resume_id: str
    stage: Literal["project", "technical", "report"]
    stage_step: Literal["background", "contribution", "implementation", "failure_tradeoff", "review"]
    experience_items: list[dict]
    active_experience_id: str | None
    candidate_answer: str | None
    evaluation: dict | None
    evidence_gaps: list[dict]
    theory_gaps: list[dict]
    followup_count: int
    events: list[dict]
    status: Literal["running", "waiting_user", "completed", "failed"]
    error: dict | None
```

所有节点输入输出必须可 JSON 序列化。随机模型调用、外部读取和数据库写入放入可重试且可记录的 task 中。写入使用 `run_id + node_name + idempotency_key` 做幂等保护。

## 6. Harness 设计

### RunPolicy

默认策略：

```python
class RunPolicy:
    max_graph_steps = 20
    max_followups_per_gap = 2
    max_tool_calls = 8
    request_timeout_seconds = 90
    node_timeout_seconds = 30
    max_output_tokens = 1800
    max_cost_usd = 0.10
```

超过预算时，系统停止继续追问，保存当前状态并输出部分报告。

### ContextBuilder

按节点构造上下文，不把完整历史重复塞入每次请求：

- 出题节点：当前项目、当前阶段、已问问题、项目摘要。
- 技术评估节点：回答原文、目标知识点、评分 rubric、历史缺口。
- 报告节点：所有缺口、原回答引用、改进提示，不重新读取无关简历内容。

### ToolGateway

第一阶段只提供内部工具：

- `load_resume_evidence`
- `select_question`
- `retrieve_rubric`
- `evaluate_answer`
- `record_gap`

每个工具统一执行参数校验、超时、重试、结果大小限制、错误分类和审计事件。

## 7. 数据存储设计

### PostgreSQL

- `interview_sessions`：用户会话和过期时间。
- `resumes`：解析后的简历版本和原始文件元数据。
- `experience_items`：项目、职责、技术栈和简历原文引用。
- `interview_turns`：问题、回答、阶段和顺序。
- `answer_evaluations`：结构化评分、证据、缺口和提示。
- `report_items`：报告展示项和优先级。
- `agent_runs`：运行状态、耗时、成本和错误摘要。
- `tool_calls`：工具调用审计记录。

### Redis

只存临时数据：流式事件、取消信号、短期锁、限流计数和缓存。核心业务状态不依赖进程内 `_interviewer_cache`。

### Qdrant/RAG

Qdrant 不作为题目主库。RAG 内容分为：

- 技术原理和评分 rubric。
- 常见错误和优秀回答特征。
- 面试案例和项目追问模板。

题目、标签、难度、关键点和已问状态使用 PostgreSQL 结构化查询。

## 8. RAG 策略

```text
PostgreSQL：精确筛选候选题和评分点
RAG：补充技术知识、rubric、案例和错误模式
LLM：生成问题、分析回答、决定追问
Memory：保存用户跨会话的能力缺口
```

检索结果必须包含 `source`、`document_version`、`chunk_id` 和分数。报告引用只允许来自当前回答、简历片段或检索结果，避免无来源结论。

## 9. 可靠性和可观测性

每次运行记录 `run_id`、`session_id`、节点名、工具名、开始结束时间、状态、重试次数、输入输出 Token 和成本。

必须覆盖：

- 模型和工具超时。
- 瞬时错误指数退避重试。
- 非瞬时错误不重试。
- 单节点失败后的降级路径。
- 用户断线后的 checkpoint 恢复。
- 同一 session 的并发锁。
- OpenTelemetry traces、metrics 和 structured logs。

## 10. 评估方案

建立最小离线数据集，每条样例包括简历片段、问题、候选回答、缺口标签和评分依据。至少评估：

- 项目证据缺口识别准确性。
- 技术关键点覆盖率。
- 追问是否针对缺口。
- 同一回答重复评估的一致性。
- RAG 引用正确率。
- 单场面试平均 Token、延迟和成本。

## 11. MCP 处理方式

MCP 暂不参与核心流程。内部节点直接调用 ToolGateway，避免出现“Agent → MCP Client → 自己的 MCP Server”的额外环路。

后续如果需要扩展，再将 `get_resume_evidence`、`search_rubric` 和 `get_report` 作为对外 MCP 适配层；届时使用 Streamable HTTP，不把当前 SSE 实现作为新主路径。

## 12. 验收标准

用户上传简历后，系统能够：

1. 解析至少一个项目和两个技术关键词。
2. 按固定五步流程完成一场面试。
3. 对核心缺口最多追问两次。
4. 服务重启或客户端断线后从最近 checkpoint 恢复。
5. 输出项目证据缺口和技术原理缺口两类报告。
6. 每个报告项包含原回答引用、缺口原因和提示式改进建议。
7. 任意模型或工具失败不会让会话静默丢失。
8. 测试覆盖状态转移、预算限制、恢复、幂等和报告结构。
