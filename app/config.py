"""
项目配置文件 —— 集中管理所有可配置项
修改此文件即可更换 API Key、模型地址、数据库路径等
"""
import os

# ===================== HuggingFace 镜像配置 =====================
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"

# ===================== 大模型配置 =====================
# 大模型 API 配置（兼容 OpenAI 接口格式）
LLM_API_KEY = os.getenv("LLM_API_KEY", "LLM_API_KEY")
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1")
LLM_MODEL_NAME = os.getenv("LLM_MODEL_NAME", "qwen-vl-plus-latest")

# ===================== 向量模型配置 =====================
# BGE-3 模型名称（sentence-transformers 加载）
EMBEDDING_MODEL_NAME = os.getenv("EMBEDDING_MODEL_NAME", "BAAI/bge-m3")

# ===================== 向量数据库配置 =====================
# Chroma 持久化存储路径
CHROMA_PERSIST_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "chroma_db")
CHROMA_COLLECTION_NAME = "hufe_rag"

# ===================== 爬虫配置 =====================
CRAWL_BASE_URL = "https://www.hufe.edu.cn/"
CRAWL_MAX_PAGES = 20
CRAWL_OUTPUT_FILE = os.path.join(os.path.dirname(os.path.dirname(__file__)), "content.txt")

# ===================== 分块配置 =====================
# 每次送给大模型分块的文本最大字符数
CHUNK_MAX_CHARS = 3000

# ===================== 问题生成配置 =====================
# 每个分块生成的问题数量
QUESTIONS_PER_CHUNK = 4

# ===================== RAG 检索配置 =====================
# 检索返回的 top-k 文档数量
RETRIEVE_TOP_K = 3

# ===================== MySQL 数据库配置 =====================
MYSQL_HOST = os.getenv("MYSQL_HOST", "localhost")
MYSQL_PORT = int(os.getenv("MYSQL_PORT", 3306))
MYSQL_USER = os.getenv("MYSQL_USER", "root")
MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD", "")
MYSQL_DATABASE = os.getenv("MYSQL_DATABASE", "rag_system")

# ===================== FastAPI 服务配置 =====================
HOST = "0.0.0.0"
PORT = 8000
