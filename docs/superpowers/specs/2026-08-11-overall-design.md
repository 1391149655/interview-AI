# Resume Drill 总体设计

## 1. 设计原则

1. **简历为事实源**：任何关于候选人经历的判断都必须能回到简历、回答或用户提供的关联资料。
2. **模型做判断，系统做约束**：GPT 不直接拥有状态、权限或流程控制权。
3. **先证据，后结论**：评分和报告先保存回答证据，再生成判断与建议。
4. **短期默认、长期授权**：面试上下文是必需能力；跨会话画像是可选能力。
5. **降级优于中断**：模型、检索或外部依赖异常时，面试必须仍可继续。

## 2. 系统上下文

```mermaid
flowchart LR
    Candidate[候选人浏览器] --> Web[FastAPI + Web UI]
    Web --> Harness[Interview Harness]
    Harness --> LLM[OpenAI GPT]
    Harness --> Redis[(Redis：会话与短期状态)]
    Harness --> Qdrant[(Qdrant：RAG 知识库)]
    Harness --> Report[评估与报告]
    Harness --> Obs[日志、Trace、Metrics]
```

## 3. 容器与部署

```mermaid
flowchart TB
    Browser --> App[app 容器 :8000]
    App --> Redis[redis 容器]
    App --> Qdrant[qdrant 容器]
    App --> OpenAI[OpenAI API]
    App --- Env[.env：OPENAI_*]
```

本地 Compose 包含 `app`、`redis`、`qdrant`。核心面试链路只强依赖 Redis；Qdrant 不可用时禁用知识库检索并保持核心面试、模型生成和报告可用。

## 4. 模块划分

| 模块 | 职责 | 当前/目标位置 |
| --- | --- | --- |
| API 层 | HTTP/WebSocket、上传、会话响应 | `server.py`，后续可迁至 `app/api/` |
| 应用服务 | 编排一次面试轮次 | `app/application/interview_service.py` |
| Harness | 状态机、预算、超时、降级、上下文裁剪 | `app/runtime/`、`app/graph/` |
| LLM 适配层 | GPT 请求、结构化输出解析、错误标准化 | 新增 `app/interview_model/` |
| 简历事实层 | 简历解析、事实/主张提取、来源引用 | `rag/document_parser.py` + 新增领域服务 |
| RAG | Rubric、追问图谱、JD 与项目辅助资料检索 | `rag/`、`app/knowledge/` |
| 评估与报告 | 规则基线、模型补充、证据化报告 | `app/evaluation/` |
| 记忆与持久化 | session、短期状态、长期训练档案 | Redis + `app/db/` |
| 观测 | trace、成本、错误、降级指标 | `app/observability.py` |

## 5. 核心数据模型

```mermaid
classDiagram
    class InterviewState {
      session_id
      stage
      topic
      current_question
      followup_count
      asked_questions
      candidate_claims
      evidence_items
      gap_items
      summary
    }
    class ResumeFact {
      fact_id
      type
      content
      source_ref
      confidence
    }
    class InterviewerDecision {
      feedback
      next_question
      topic
      follow_up
      gaps
      confidence
    }
    class EvidenceItem {
      answer_excerpt
      source_ref
      finding
      severity
    }
    InterviewState --> ResumeFact
    InterviewState --> EvidenceItem
    InterviewerDecision --> EvidenceItem
```

### 5.1 结构化 LLM 决策契约

```json
{
  "feedback": "先肯定或指出本轮回答的关键问题。",
  "next_question": "一条具体、可回答的下一问。",
  "topic": "project|fundamentals|role_specialty|cross_validation",
  "follow_up": true,
  "gaps": [
    {
      "gap_type": "missing_metric",
      "answer_excerpt": "优化了性能",
      "reason": "缺少优化前后指标与定位依据",
      "severity": "medium",
      "hint": "补充基线、定位、方案和结果"
    }
  ],
  "confidence": 0.82
}
```

服务端必须校验字段、枚举值、长度和追问预算；不合格输出视为模型失败并触发降级。

## 6. 面试状态机

```mermaid
stateDiagram-v2
    [*] --> ResumePending
    ResumePending --> SelfIntroduction: 简历上传成功
    SelfIntroduction --> InterviewPlanning: 收到自我介绍
    InterviewPlanning --> ProjectDeepDive
    InterviewPlanning --> Fundamentals
    InterviewPlanning --> RoleSpecialty
    InterviewPlanning --> CrossValidation
    ProjectDeepDive --> InterviewPlanning: 评估后
    Fundamentals --> InterviewPlanning: 评估后
    RoleSpecialty --> InterviewPlanning: 评估后
    CrossValidation --> InterviewPlanning: 评估后
    InterviewPlanning --> Completed: 用户结束 / 达到轮次预算
    Completed --> ReportReady
```

## 7. 一轮面试的数据流

1. API 接收用户回答和 session 标识。
2. 应用服务载入 `InterviewState`、简历事实、短期记忆和当前主题。
3. 规则评估器先产生最小基线：回答长度、证据要素、已有追问次数、候选人主张覆盖情况。
4. Context Builder 裁剪上下文：仅提供相关简历事实、最近对话摘要、当前问题、回答、RAG Rubric 和预算。
5. `InterviewModel` 生成 `InterviewerDecision`。
6. Harness 校验模型输出：问题是否越界、是否重复、是否超过追问次数；必要时重写主题或降级。
7. 合并规则基线与模型缺口，保存 Evidence、Gap、状态和可观测事件。
8. 返回既有 API 字段：`text`、`stage`、`report_items`、`image_url`。

## 8. RAG 设计

### 8.1 索引分区

| 分区 | 数据 | 检索时机 |
| --- | --- | --- |
| `rubric` | 技术评分标准与关键点 | 评估回答时 |
| `followup_graph` | 概念到追问的关系 | 选择下一问时 |
| `job_profile` | JD、岗位能力模型 | 创建面试计划时 |
| `project_reference` | 用户授权的 GitHub/设计资料 | 项目深挖和核验时 |

### 8.2 检索约束

- 简历内容不与公共知识库混淆；它以 session 事实对象传入。
- RAG 返回条目携带 `source_ref`、分区、置信度和摘要。
- 无相关资料时，模型仅根据简历、回答和通用岗位规则提问，不编造知识库结论。

## 9. 记忆设计

### 9.1 短期记忆

Redis 以 `session_id` 保存有 TTL 的 `InterviewState` 与紧凑摘要。保存完整问题历史、证据、缺口和当前预算；Context Builder 只取与本轮有关的信息，防止上下文无限增长。

### 9.2 长期记忆

关系库保存用户授权后的 `TrainingProfile`、`WeaknessTrend`、`PracticeHistory` 与 `TrainingPlan`。长期层不保存 API Key，不将全部原始对话作为默认档案，并提供删除与到期任务。

## 10. 可靠性、安全与观测

| 场景 | 处理 |
| --- | --- |
| OpenAI 超时/5xx | 有界重试；失败后进入规则降级问题。 |
| LLM 结构异常 | 拒绝输出，记录解析错误，使用规则问题。 |
| Qdrant 不可用 | 跳过 RAG，保留简历驱动面试与报告。 |
| Redis 不可用 | 返回明确会话不可恢复提示，不伪造持久状态。 |
| API Key | 仅从 `.env` 进入后端；禁止日志、前端或报告输出。 |
| 隐私删除 | 支持清除简历、会话、长期档案和关联项目资料。 |

观测指标包括每轮 LLM 延迟、调用成功率、降级率、RAG 命中率、重复问题率、会话完成率、token 与成本。

## 11. API 边界

现有接口保持兼容：

- `POST /api/resume/upload`
- `POST /api/chat`
- `WS /ws/chat`
- `POST /api/knowledge/upload`
- `POST /api/knowledge/url`
- `GET /api/knowledge/list`

后续可新增但不破坏旧接口：

- `POST /api/interviews/{session_id}/complete`：显式结束并生成报告。
- `GET /api/interviews/{session_id}/report`：获取会后报告。
- `GET/PUT/DELETE /api/training-profile`：管理长期记忆授权与档案。

## 12. 分阶段交付

1. **MVP 面试真实性**：自我介绍、GPT 决策、结构化下一问、规则降级、报告证据。
2. **面试深度**：简历事实/主张提取、主题计划器、RAG Rubric 与追问图谱。
3. **个人训练闭环**：长期记忆授权、训练计划、趋势报告与复练。
4. **生产化**：持久化状态、完整 Trace/成本面板、离线评估集、压测与部署。
