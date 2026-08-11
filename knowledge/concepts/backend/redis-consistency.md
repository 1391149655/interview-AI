id: concept.redis-consistency
version: "1.0"
title: Redis 缓存一致性
source_ref: internal-concept/backend-v1

summary: Cache Aside 的读写路径、失效边界和最终一致性风险。

## Must know

- 说明缓存未命中、回填和更新的完整路径。
- 解释数据库与缓存更新顺序，以及删除失败如何恢复。
- 能结合命中率、延迟和一致性要求说明取舍。

## Common mistakes

- 认为数据库和缓存可以天然原子更新。
- 只说“加锁”，却没有说明锁粒度、超时和降级。
