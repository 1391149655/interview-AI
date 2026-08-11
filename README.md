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

## GPT 面试官本地验收

1. 复制环境变量模板，并在 `.env` 中填写自己的 OpenAI API Key：

   ```bash
   copy .env.example .env
   ```

   至少配置 `OPENAI_API_KEY`；可按需调整 `OPENAI_BASE_URL`、`OPENAI_MODEL` 和
   `OPENAI_TIMEOUT_SECONDS`（Compose 默认值为 20 秒）。不要把 `.env` 提交到 Git。

2. 启动本地服务：

   ```bash
   docker compose up --build -d
   curl http://localhost:8000/api/health
   ```

   健康检查返回 `status=online` 后，打开 `http://localhost:8000`。

3. 上传一份简历，发送“开始面试”。面试官应先邀请你进行自我介绍。

4. 发送包含项目、技术栈或职责的自我介绍。下一题应结合该介绍和已上传简历进行追问；
   若模型不可用或输出不符合约束，系统会继续使用规则追问，保证面试链路不被中断。

`OPENAI_API_KEY` 仅通过运行时环境变量传入容器：不会写入镜像、示例文件或日志。当前
Compose 会同时启动 Qdrant；若本机镜像拉取受限，可先启动并验证 `app + redis` 核心链路，
知识库相关功能在 Qdrant 未就绪时不可用，但简历上传、开场自我介绍和规则降级链路仍可验收。
