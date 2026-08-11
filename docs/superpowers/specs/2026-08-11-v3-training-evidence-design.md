# Resume Drill V3：长期训练与代码证据设计

状态：设计稿，待用户评审  
版本：V3  
日期：2026-08-11

## 1. 目标与定位

V2 已经实现了“简历驱动、自我介绍后动态追问、模型异常可降级”的单次面试闭环。V3 的目标不是继续增加模型调用次数，而是把产品升级为面向个人求职者的长期训练系统：

> 系统能够结合岗位要求、用户回答和用户授权的 GitHub 代码证据，识别能力缺口，生成训练任务，并在下一次面试中验证能力是否提升。

V3 的核心闭环：

```text
简历 / JD / GitHub
        ↓
能力画像与面试目标
        ↓
结构化面试
        ↓
回答证据 + 代码证据 + rubric
        ↓
能力缺口与报告
        ↓
训练任务
        ↓
复测与能力趋势
```

## 2. 设计原则

1. CRG 负责代码结构事实，RAG 负责知识和评价依据，LLM 负责综合决策。
2. 代码证据只能说明“仓库中发现了什么”，不能直接证明“候选人亲自完成了什么”。
3. 所有模型结论必须尽可能关联回答片段、代码位置或知识库来源。
4. 代码分析是异步任务，不能阻塞用户开始面试。
5. 默认只读、最小权限、禁止执行用户仓库代码。
6. 核心状态和评分由后端服务控制，MCP 只能读取代码证据，不能直接修改面试状态。
7. V3.1 先完成可持久化的训练基础设施，再扩展复杂 Agent 能力。

## 3. V3 范围

### 3.1 本版本包含

- 用户目标岗位与 JD 解析；
- 能力维度和岗位 rubric；
- 面试、回答、证据、报告持久化；
- Redis 短期会话状态；
- GitHub 仓库 URL 接入；
- 安全浅克隆和异步代码分析任务；
- Code Review Graph 结构分析；
- 代码证据快照；
- RAG 检索 rubric、知识点、JD 和项目文档；
- 基于代码证据与 RAG 依据的动态追问；
- 多次面试后的能力趋势；
- 根据缺口生成训练任务；
- 训练结果复测。

### 3.2 本版本不包含

- 自动执行用户仓库代码、安装用户依赖或运行用户测试；
- 修改用户 GitHub 仓库或自动提交代码；
- 默认接入 30 个 CRG MCP 工具；
- 自动判断候选人“造假”；
- 无授权读取私有仓库；
- 多 Agent 自由协作和无限工具循环；
- 默认永久保存完整源码和完整对话。

## 4. 总体架构

```text
┌────────────────────────────────────────────────────┐
│ Web / FastAPI                                       │
│ Resume · JD · GitHub · Interview · Training         │
└───────────────┬────────────────────────────────────┘
                ▼
┌────────────────────────────────────────────────────┐
│ Application Services                                │
│ Interview · Repository · Evidence · Training        │
└───────┬───────────────┬──────────────┬─────────────┘
        ▼               ▼              ▼
┌──────────────┐ ┌──────────────┐ ┌───────────────┐
│ PostgreSQL   │ │ Redis        │ │ Task Worker    │
│ 长期事实/趋势 │ │ 短期状态/锁   │ │ Clone/CRG/RAG  │
└──────────────┘ └──────────────┘ └──────┬────────┘
                                        ▼
                              ┌────────────────────┐
                              │ Evidence Pipeline  │
                              │ Git + CRG + RAG     │
                              └─────┬────────┬─────┘
                                    ▼        ▼
                            ┌───────────┐ ┌──────────┐
                            │ CRG Graph │ │ Qdrant   │
                            │ 代码事实  │ │ rubric   │
                            └─────┬─────┘ │ 知识依据 │
                                  └───────┬┘
                                          ▼
                                ┌────────────────┐
                                │ DeepSeek       │
                                │ 面试决策/报告   │
                                └────────────────┘
```

## 5. 核心职责边界

### 5.1 CRG：代码事实层

CRG 在隔离工作目录中构建代码图，提取：

- 文件、模块、类、函数和导入关系；
- 调用者、被调用者、继承和测试关系；
- 架构社区、核心节点和桥接节点；
- 关键执行流；
- 未测试热点和结构知识缺口。

V3 初期只允许调用只读能力：

```text
build_or_update_graph_tool
list_graph_stats_tool
get_architecture_overview_tool
query_graph_tool
traverse_graph_tool
list_flows_tool
get_flow_tool
get_knowledge_gaps_tool
get_hub_nodes_tool
get_bridge_nodes_tool
get_suggested_questions_tool
get_review_context_tool
```

禁止开放 `apply_refactor_tool` 和其他写操作工具。

### 5.2 RAG：评价依据层

RAG 不再承担“题库随机召回”，而是检索：

- 岗位能力 rubric；
- 后端、算法、Agent、测试知识点；
- 系统设计评价标准；
- JD 要求和权重；
- 用户授权的 README、设计文档和项目说明。

每个检索结果必须保留 `source_id`、`source_type`、`content`、`score` 和版本信息，报告不得引用无法追溯的知识。

### 5.3 DeepSeek：决策层

模型输入由后端裁剪和分隔：

- 简历事实；
- 当前回答；
- 代码证据摘要；
- RAG rubric；
- 当前能力维度和剩余追问预算。

模型输出必须为结构化决策，包括下一题、主题、反馈、缺口、证据引用和置信度。模型不能直接写数据库，所有状态变化由应用服务执行。

### 5.4 Harness：控制层

Harness 负责：

- 每轮最多调用工具数量；
- 单工具超时；
- 总任务超时；
- 重试和熔断；
- 仓库大小和文件数量限制；
- 模型 token 预算；
- 重复问题检测；
- 代码证据状态检查；
- 失败降级；
- 事件记录和 trace_id。

## 6. GitHub 与 CRG 分析链路

### 6.1 用户流程

```text
提交 GitHub URL
        ↓
返回 task_id，不阻塞面试
        ↓
后台校验 URL 和权限
        ↓
浅克隆指定分支
        ↓
生成 .code-review-graphignore
        ↓
CRG build
        ↓
提取代码证据快照
        ↓
状态变为 ready
```

### 6.2 任务状态

```text
pending
  → cloning
  → indexing
  → extracting_evidence
  → ready
```

失败状态：

```text
clone_failed
private_repo_unauthorized
repository_too_large
build_timeout
unsupported_repository
evidence_failed
```

### 6.3 约束

- 只允许 GitHub 或配置的企业 Git 域名；
- 默认 `--depth 1 --single-branch`；
- 默认只分析指定分支最新 commit；
- 单仓库最大 200 MB；
- 单仓库最大 10,000 个文件；
- 单文件最大 2 MB；
- 最大分析时间 60 秒；
- 禁止执行源码、安装依赖和运行测试；
- 完成或失败后删除临时工作目录；
- 以 `repository_url + commit_sha` 做证据缓存键。

### 6.4 代码证据模型

```json
{
  "repository": "owner/name",
  "commit_sha": "...",
  "languages": ["Python", "TypeScript"],
  "architecture": {
    "communities": [],
    "hub_nodes": [],
    "bridge_nodes": []
  },
  "flows": [],
  "evidence": [
    {
      "claim": "使用 Redis 做缓存",
      "status": "supported|partial|not_found|unavailable",
      "files": [],
      "symbols": [],
      "confidence": 0.0
    }
  ],
  "knowledge_gaps": [],
  "source_commit": "..."
}
```

`status=not_found` 只代表当前代码图中没有找到证据，不代表候选人虚假。

## 7. RAG 数据模型与检索策略

知识条目至少包含：

```text
knowledge_id
source_type: rubric | jd | concept | project_doc
skill_dimension
title
content
version
source_ref
metadata
```

检索流程：

```text
当前回答 / 当前代码缺口
        ↓
确定能力维度
        ↓
召回 rubric 和知识点
        ↓
按岗位权重重排
        ↓
限制 top-k 和总 token
        ↓
交给 DeepSeek 生成问题与评价
```

CRG 提供代码事实，RAG 提供“评价这个事实需要看什么”，两者不互相替代。

## 8. 长期训练数据模型

建议新增以下持久化实体：

```text
User
 ├── Resume
 ├── TargetRole / JobDescription
 ├── RepositoryConnection
 ├── InterviewSession
 │    ├── InterviewTurn
 │    ├── EvidenceReference
 │    └── Assessment
 ├── CapabilityProfile
 │    └── CapabilitySnapshot
 └── TrainingTask
      └── TrainingAttempt
```

### CapabilitySnapshot

```text
dimension
score
confidence
evidence_refs
source_interview_id
created_at
```

### TrainingTask

```text
dimension
task_type: oral | fundamentals | coding | system_design
objective
required_points
source_gaps
acceptance_criteria
status
due_at
```

## 9. API 草案

```text
POST /api/jobs
POST /api/repositories/analyze
GET  /api/repositories/{task_id}
GET  /api/repositories/{task_id}/evidence
POST /api/interviews
POST /api/interviews/{id}/turns
GET  /api/interviews/{id}/report
GET  /api/capabilities
GET  /api/training/tasks
POST /api/training/tasks/{id}/attempts
```

V2 的 `/api/chat` 保留兼容，V3 新接口逐步承载持久化面试流程。

## 10. 安全与隐私

- 私有仓库通过 OAuth 或只读 Token 接入；
- Token 不进入 prompt、日志和报告；
- 默认不保存源码，只保存结构化证据和必要片段；
- 临时 Clone 目录自动清理；
- 所有代码证据绑定 commit SHA；
- 用户可以删除仓库、证据和训练历史；
- 关闭云端 embedding，优先使用本地 embedding；
- 代码分析容器禁止网络出站和源码执行；
- 任务、仓库、用户之间进行租户隔离。

## 11. 可观测性与成本

每个分析任务和面试回合使用 `trace_id`，至少记录：

- clone 延迟；
- CRG 构建耗时；
- CRG 工具调用次数、耗时和错误类型；
- RAG 检索耗时、命中数和来源；
- LLM 首 token 延迟、总延迟、输入输出 token；
- 单次面试成本估算；
- 降级次数和原因。

禁止记录 API Key、完整简历正文和完整源码。

## 12. 分阶段交付

### V3.1：持久化训练底座

完成 PostgreSQL 模型、Redis 会话、面试和报告持久化、能力快照和基础认证。验收：服务重启后，历史面试和能力趋势仍可查询。

### V3.2：JD 与 RAG Rubric

完成岗位画像、能力权重、rubric 入库、检索和来源绑定。验收：同一回答在不同岗位下得到不同的追问重点。

### V3.3：GitHub + CRG 代码证据

完成异步仓库任务、浅克隆、CRG 构图、只读 MCP 工具白名单、证据快照和缓存。验收：用户提交仓库后，面试官能基于实际模块和调用链追问。

### V3.4：训练任务与复测

完成口述、八股、编码和系统设计训练任务，以及复测后的能力趋势更新。验收：用户完成训练后，下一场面试能验证对应缺口是否改善。

### V3.5：生产治理

完成 OpenTelemetry、成本监控、限流、配额、数据删除、离线评估集和多副本部署。

## 13. 验收标准

1. 用户可以提交公开 GitHub URL，系统异步返回分析任务。
2. 系统不会执行仓库代码，不会把源码上传到未经授权的第三方服务。
3. CRG 失败时面试仍能基于简历继续进行。
4. CRG 产出的每条证据绑定文件、符号或 commit 信息。
5. RAG 检索结果绑定 rubric 或知识来源。
6. 模型问题同时受代码证据、RAG 依据和追问预算约束。
7. 用户能查看能力缺口、历史趋势和训练任务。
8. 训练任务完成后可重新进入面试验证。
9. 服务重启不丢失长期数据。
10. 关键链路具备失败分类、耗时和成本指标。

## 14. 明确结论

V3 中 CRG、RAG、DeepSeek 和 Harness 的职责如下：

```text
CRG      = 用户项目中实际存在什么
RAG      = 行业标准和岗位要求是什么
DeepSeek = 基于证据下一步问什么
Harness  = 如何限制风险并保证流程继续
Postgres = 用户长期训练历史是什么
Redis    = 当前这场面试正在发生什么
```

这套边界可以让系统从“基于简历的 AI 问答”升级为“基于代码证据和长期能力变化的面试训练系统”。
