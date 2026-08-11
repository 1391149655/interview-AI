# Resume Drill V2 实现报告

日期：2026-08-11  
分支：`m-feature-dr-v1`  
版本提交：`38ff4d8`

## 1. V2 要解决的问题

V1 的面试链路虽然能保存简历并返回问题，但核心问题是：面试官的提问主要由固定规则决定，模型没有真正参与“理解回答、判断缺口、选择下一题”的过程。

V2 将系统改造成“简历约束下的 AI 面试官”：

```text
上传简历
    ↓
面试官邀请自我介绍
    ↓
规则评估 + DeepSeek 分析回答
    ↓
结合简历事实生成下一道具体问题
    ↓
记录证据缺口与改进提示
    ↓
模型异常时由 Harness 降级到规则追问
```

核心原则是：模型负责理解、判断和生成；服务层负责状态、预算、异常和报告一致性。

## 2. 已实现功能

### 2.1 简历驱动的开场

面试会话没有简历时会阻止进入技术面试；上传简历后，第一轮不再直接抛出固定技术题，而是邀请候选人进行 1—2 分钟自我介绍，并要求重点说明：

- 与简历最相关的项目；
- 自己承担的职责；
- 使用的技术方向。

简历内容通过 Redis 按 `resume:{session_id}` 保存，并在会话开始时加载。当前服务只截取简历前 500 个字符作为本轮项目事实摘要。

### 2.2 自我介绍后的动态追问

候选人提交自我介绍后，服务将以下信息交给面试决策模型：

- 简历事实；
- 本轮自我介绍摘要；
- 当前面试问题；
- 候选人回答；
- 当前追问次数。

模型需要返回结构化决策：

```json
{
  "feedback": "对当前回答的简短评价",
  "next_question": "下一道具体问题",
  "topic": "project|fundamentals|role_specialty|cross_validation",
  "follow_up": true,
  "gaps": [],
  "confidence": 0.8
}
```

因此下一题不再是固定的“请继续说明项目”，而是可以针对回答中的事实追问，例如 Redis 使用场景、缓存一致性、性能基线、个人贡献和瓶颈定位过程。

### 2.3 结构化输出校验

`app/interview_model.py` 定义了 `OpenAIInterviewModel` 适配器和 `InterviewerDecision` 数据结构。

适配器会校验：

- 返回值是否为合法 JSON；
- `topic` 是否属于允许的面试主题；
- `severity` 是否属于 `low|medium|high`；
- `confidence` 是否在 0—1 之间；
- 下一题是否为空；
- 每一个 gap 是否包含回答片段、原因、严重程度和提示。

不符合约束的结果直接视为无效决策，不会污染面试状态。

### 2.4 证据型面试报告

V2 报告不是简单的总分或泛化评价，而是把缺口转成结构化报告项：

```text
gap_type
answer_excerpt
gap_reason
severity
hint
confidence
```

例如一次真实自测中，DeepSeek 根据候选人的回答识别出：

- `detail_depth`：只重复简历内容，没有说明技术细节；
- `role_responsibility`：没有明确个人负责的部分。

同时，原有规则评估结果仍会保留。模型报告只追加，不覆盖规则报告，便于后续做证据追踪和多来源对比。

### 2.5 Harness 可靠性边界

V2 把模型调用放在可靠性边界内：

- 模型调用异常：回退到规则追问；
- 模型返回坏 JSON：回退到规则追问；
- 模型返回空决策：回退到规则追问；
- 模型建议继续追问但预算已耗尽：回退到规则流程；
- 自我介绍上下文最多保留 1200 字符；
- 模型只在自我介绍后的决策点调用一次，避免每轮重复消耗模型额度；
- API Key 不写入镜像、日志、前端或报告。

这部分是 V2 最重要的工程能力：LLM 是可替换、可失败的依赖，而不是整个服务的单点故障。

### 2.6 DeepSeek V4 Flash 接入

当前默认支持 DeepSeek 的 OpenAI 兼容接口：

```text
DEEPSEEK_API_KEY=...
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-v4-flash
```

当 `DEEPSEEK_API_KEY` 存在时，配置层优先使用 DeepSeek，即使旧环境中残留 OpenAI 配置也不会抢占供应商选择。未配置 DeepSeek 时，仍保留 OpenAI 兼容配置作为回退。

## 3. 系统架构

```text
┌──────────────────────────────────────────────┐
│                 FastAPI / server.py           │
│  /api/resume/upload   /api/chat   /ws/chat    │
└───────────────┬──────────────────────────────┘
                │
                ▼
┌──────────────────────────────────────────────┐
│             InterviewService                  │
│  session state / intro flow / report merge    │
└───────┬───────────────────────┬──────────────┘
        │                       │
        ▼                       ▼
┌───────────────┐       ┌──────────────────────┐
│ Rule Evaluator│       │ OpenAIInterviewModel │
│ baseline gaps │       │ DeepSeek adapter     │
└───────┬───────┘       └──────────┬───────────┘
        │                          │
        └──────────────┬───────────┘
                       ▼
              ┌──────────────────┐
              │ ReportBuilder    │
              │ evidence gaps    │
              └──────────────────┘

Redis：简历和会话外部数据
Docker：app + Redis，本地可部署
Qdrant：知识库基础设施，当前不是动态面试决策的必需依赖
```

## 4. 技术选型与原因

### FastAPI

保留现有 FastAPI 服务作为入口，原因是项目已经具备 HTTP、WebSocket、文件上传和静态资源能力。V2 只替换面试应用服务，不改变前端依赖的 API 字段，降低迁移风险。

### LangChain ChatOpenAI 适配层

代码使用 `ChatOpenAI` 作为 OpenAI-compatible 客户端，而不是把 DeepSeek SDK 直接写死在业务服务中。DeepSeek 提供 OpenAI Chat Completions 兼容接口，因此这一层可以复用：

- DeepSeek V4 Flash；
- OpenAI；
- 其他 OpenAI-compatible 网关。

供应商差异被限制在配置层和 `invoke(prompt)` 适配器中，面试状态机不感知供应商。

### Redis

Redis 用于保存简历文本和跨请求可访问的数据，原因是 `/api/chat` 每次请求都可能由不同线程处理，不能依赖单次 HTTP 请求内存。当前 `InterviewService` 的运行态仍是进程内字典，适合单机 MVP；多副本部署前需要把会话状态也迁移到 Redis 或数据库。

### 规则评估 + LLM 决策

没有把所有判断都交给 LLM，主要考虑：

- 规则评估可重复，适合作为基线；
- LLM 结果不稳定，需要可解释的兜底；
- 服务必须在 API 超时、额度耗尽和结构化输出失败时继续运行；
- 两类结果并存，方便对比模型判断和规则判断。

### Dataclass + Protocol

`InterviewerDecision` 使用 dataclass 表达模型输出，`InterviewerModel` 使用 Protocol 定义服务依赖。这样测试可以注入 Fake Model，不需要真实 API Key；未来也可以替换为其他模型、离线评估器或本地模型。

### Docker Compose

Compose 将 app 和 Redis 编排在一起，Key 通过运行时环境变量传递，不写入镜像层。Qdrant 保留为知识库服务，但当前核心面试链路在 Qdrant 不可用时仍可以启动和验证。

## 5. API 链路

### 上传简历

```http
POST /api/resume/upload
Content-Type: multipart/form-data
```

行为：解析文件、写入 Redis、清理当前 session 状态。

### 开始面试

```http
POST /api/chat?session_id=<id>&query=开始面试
```

返回首轮自我介绍邀请。

### 提交自我介绍

```http
POST /api/chat?session_id=<id>&query=<自我介绍内容>
```

返回模型反馈、动态下一题和当前报告项。

响应字段保持兼容：

```json
{
  "text": "...",
  "image_url": null,
  "stage": "project",
  "report_items": []
}
```

## 6. 测试与验证

当前验证包括：

- 结构化模型成功解析；
- 非 JSON 返回降级；
- 模型调用异常降级；
- 首轮自我介绍邀请；
- 动态下一题；
- 长自我介绍截断；
- 模型只调用一次；
- 模型 gap 合并到报告；
- 追问预算耗尽降级；
- API Key 配置和无 Key 规则回退；
- Docker Compose 配置校验；
- Docker app + Redis 健康检查；
- DeepSeek V4 Flash 真实调用；
- 真实面试链路返回模型生成的动态追问。

代码测试结果：`41 passed`。

## 7. 当前明确的限制

V2 是可运行的 AI 面试 MVP，不应被描述为完整生产系统。当前限制包括：

1. 会话状态主要保存在单进程内存，app 多副本部署会丢失或分裂状态。
2. 当前只把简历摘要作为事实源，GitHub 代码审查、岗位 JD、技能知识库还没有接入动态决策主链路。
3. RAG 目录和 Qdrant 基础设施仍存在，但当前 RAG 更偏知识库能力，尚未成为每一道面试题的必经步骤。
4. MCP 仍是可选扩展，没有强行接入默认面试链路；当前动态追问不需要外部工具调用。
5. 报告目前是会话级结构化结果，还没有形成跨会话长期训练档案、趋势图和训练计划。
6. 当前模型调用错误已经能安全降级，但错误类型、延迟、token 和费用指标还没有完整接入可观测面板。
7. API 尚未加入用户认证、访问控制和速率限制，不适合直接暴露到公网。

## 8. V3 建议路线

下一版应优先补以下能力：

1. 将会话状态迁移到 Redis/数据库，支持多用户和多副本。
2. 引入岗位画像、能力维度和评分 rubric，让模型问题选择有稳定的评价目标。
3. 将 RAG 用于检索 rubric、八股知识和项目核验材料，而不是简单把题库塞进向量库。
4. 接入 GitHub 只读分析，建立“简历声明—代码证据—面试回答”的交叉验证链路。
5. 增加 OpenTelemetry trace、token/cost metrics、模型失败分类和离线评估集。
6. 在面试结束时生成面试官视角的总结、能力雷达、证据缺口和可执行训练计划。

## 9. 结论

V2 的核心交付不是“换了一个模型”，而是把项目从固定问答 Demo 推进成了一个有状态、有结构化决策、有证据报告、有失败降级的 AI 面试服务。

模型决定问题能否动态理解，Harness 决定服务能否稳定运行。当前 DeepSeek V4 Flash 已经真正进入第二轮面试决策链路；当模型不可用时，规则系统仍然保证面试不会直接中断。
