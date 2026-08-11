"""
统一配置管理模块
从 .env 文件加载所有配置项，提供工厂方法创建常用对象。
"""
import os
from dotenv import load_dotenv
from pathlib import Path

# 加载 .env
PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")

# ========== LLM 配置 ==========
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "")
if DEEPSEEK_API_KEY:
    OPENAI_API_KEY = DEEPSEEK_API_KEY
    OPENAI_BASE_URL = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com/v1")
    OPENAI_MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")
else:
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY") or os.getenv("LLM_API_KEY", "")
    OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL") or os.getenv(
        "LLM_API_BASE", "https://api.openai.com/v1"
    )
    OPENAI_MODEL = os.getenv("OPENAI_MODEL") or os.getenv("LLM_MODEL", "gpt-4o-mini")
OPENAI_FAST_MODEL = os.getenv("OPENAI_FAST_MODEL") or os.getenv("LLM_MODEL_FAST", OPENAI_MODEL)

# Backward-compatible aliases for the existing server and optional TTS code.
LLM_API_KEY = OPENAI_API_KEY
LLM_API_BASE = OPENAI_BASE_URL
LLM_MODEL = OPENAI_MODEL
LLM_MODEL_FAST = OPENAI_FAST_MODEL
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "BAAI/bge-m3")

# ========== TTS 配置 ==========
TTS_MODEL = os.getenv("TTS_MODEL", "FunAudioLLM/CosyVoice2-0.5B")
TTS_VOICE = os.getenv("TTS_VOICE", "speech:wusij:11wg2rqmjf:etmlhlorymvwznzzbvbc")

# ========== 搜索 ==========
SERPAPI_API_KEY = os.getenv("SERPAPI_API_KEY", "")
os.environ["SERPAPI_API_KEY"] = SERPAPI_API_KEY

# ========== Redis ==========
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

# ========== Qdrant ==========
QDRANT_PATH = os.getenv("QDRANT_PATH", "local_qdrant")
QDRANT_URL = os.getenv("QDRANT_URL", "")
QDRANT_COLLECTION = os.getenv("QDRANT_COLLECTION", "interview-knowledge")

# ========== 端口 ==========
SERVER_PORT = int(os.getenv("SERVER_PORT", "8000"))
MCP_PORT = int(os.getenv("MCP_PORT", "8001"))
RESUME_RETENTION_DAYS = int(os.getenv("RESUME_RETENTION_DAYS", "7"))

# ========== 路径 ==========
STATIC_DIR = PROJECT_ROOT / "static"
STATIC_IMAGE_DIR = STATIC_DIR / "images"
SKILLS_DIR = PROJECT_ROOT / "skills"

# 确保目录存在
STATIC_IMAGE_DIR.mkdir(parents=True, exist_ok=True)


def get_llm(temperature=0.4, max_tokens=2000):
    """创建 ChatOpenAI 实例（主模型）"""
    from langchain_openai import ChatOpenAI
    return ChatOpenAI(
        model=LLM_MODEL,
        temperature=temperature,
        max_tokens=max_tokens,
        openai_api_key=LLM_API_KEY,
        openai_api_base=LLM_API_BASE,
        tiktoken_model_name="gpt-4",
    )


def get_fast_llm(temperature=0.1, max_tokens=50):
    """创建轻量 ChatOpenAI 实例（用于阶段检测等简单任务）"""
    from langchain_openai import ChatOpenAI
    return ChatOpenAI(
        model=LLM_MODEL_FAST,
        temperature=temperature,
        max_tokens=max_tokens,
        openai_api_key=LLM_API_KEY,
        openai_api_base=LLM_API_BASE,
        tiktoken_model_name="gpt-4",
    )


def get_embeddings():
    """创建 Embeddings 实例"""
    from langchain_openai import OpenAIEmbeddings
    return OpenAIEmbeddings(
        model=EMBEDDING_MODEL,
        openai_api_key=LLM_API_KEY,
        openai_api_base=LLM_API_BASE,
        check_embedding_ctx_length=False,
    )


def get_qdrant_client():
    """创建 Qdrant 客户端"""
    from qdrant_client import QdrantClient
    if QDRANT_URL:
        return QdrantClient(url=QDRANT_URL)
    return QdrantClient(path=QDRANT_PATH)


def get_redis_client():
    """创建 Redis 客户端"""
    import redis
    return redis.Redis.from_url(REDIS_URL, decode_responses=True)
