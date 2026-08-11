id: concept.agent-tool-calling
version: "1.0"
title: Agent 工具调用可靠性
source_ref: internal-concept/agent-v1

summary: 将模型发起的工具调用当作不确定的远程 RPC，建立可控边界。

## Must know

- 为工具定义输入输出契约、超时、重试和幂等策略。
- 限制单轮调用次数、总预算和循环终止条件。
- 使用 trace、工具结果摘要和失败原因支撑调试与评估。

## Common mistakes

- 把本地函数调用当成永不失败的同步操作。
- 让模型无限制选择工具或直接修改关键状态。
