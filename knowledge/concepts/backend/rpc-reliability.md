id: concept.rpc-reliability
version: "1.0"
title: RPC 调用可靠性
source_ref: internal-concept/backend-v1

summary: 网络调用中的超时、重试、幂等和限流边界。

## Must know

- 区分连接、请求和端到端任务超时。
- 只对可重试错误重试，并使用退避和上限。
- 说明副作用接口如何使用幂等键避免重复执行。

## Common mistakes

- 对所有异常无限重试。
- 忽略重试风暴、下游限流和非幂等副作用。
