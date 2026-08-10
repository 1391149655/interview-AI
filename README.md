# Resume Drill

基于个人简历的智能面试训练系统。面试官只围绕简历中的经历进行追问，并把回答中的证据缺口沉淀为反馈报告。

## 项目结构

```text
server.py                 兼容启动入口
app/
  core/config.py          环境配置与基础设施工厂
  tools.py                检索、搜索等工具
  application/            面试应用服务
  runtime/                harness 运行策略与可靠性
  evaluation/             回答评估与反馈报告
  domain/                 面试状态与领域模型
rag/                      文档解析、索引与混合检索
skills/                   可配置面试能力模块
integrations/             可选外部集成（MCP 暂不接入主链路）
static/                   前端页面、样式与模块化脚本
docs/                     设计文档与实现计划
```

## 启动

```bash
pip install -r requirements.txt
python server.py
```

访问 `http://localhost:8000`。

## Docker 本地部署

首次使用时复制环境变量模板并填写 LLM API：

```bash
copy .env.example .env
docker compose up --build
```

应用、Redis 和 Qdrant 会一起启动。浏览器访问 `http://localhost:8000`；停止服务使用：

```bash
docker compose down
```

数据默认保存在 Docker volumes 中。若要连同本地数据一起清理，使用 `docker compose down -v`。

MCP 是可选扩展，不参与默认面试流程：

```bash
python -m integrations.mcp_server
```

## 测试

```bash
pytest -q
```
