id: concept.testing-strategy
version: "1.0"
title: 测试金字塔与回归策略
source_ref: internal-concept/testing-v1

summary: 用不同成本和反馈速度的测试层覆盖业务行为与系统边界。

## Must know

- 说明单元、集成和端到端测试各自验证的边界。
- 为外部依赖、异步流程和失败路径设计可重复测试。
- 根据风险、反馈速度和维护成本安排测试比例。

## Common mistakes

- 只追求覆盖率数字而不覆盖关键风险。
- 所有行为都依赖慢且脆弱的端到端测试。
