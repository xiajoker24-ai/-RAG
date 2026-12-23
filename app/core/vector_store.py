"""
向量入库模块 —— 使用 BGE-3 模型对问题进行向量化，存入 Chroma 向量数据库
每个向量的元数据存储对应的分块原文
"""
import uuid
import chromadb
from sentence_transformers import SentenceTransformer
from app.config import EMBEDDING_MODEL_NAME, CHROMA_PERSIST_DIR, CHROMA_COLLECTION_NAME


# 全局缓存模型实例，避免重复加载
_embedding_model = None


def get_embedding_model() -> SentenceTransformer:
    """获取（或首次加载）BGE-3 向量模型"""
    global _embedding_model
    if _embedding_model is None:
        print(f"[向量模型] 正在加载 {EMBEDDING_MODEL_NAME} ...")
        _embedding_model = SentenceTransformer(EMBEDDING_MODEL_NAME)
        print("[向量模型] 加载完成")
    return _embedding_model


def get_chroma_collection():
    """获取（或创建）Chroma 持久化集合"""
    client = chromadb.PersistentClient(path=CHROMA_PERSIST_DIR)
    collection = client.get_or_create_collection(
        name=CHROMA_COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )
    return collection


def embed_texts(texts: list[str]) -> list[list[float]]:
    """使用 BGE-3 对文本列表生成向量"""
    model = get_embedding_model()
    embeddings = model.encode(texts, show_progress_bar=False, normalize_embeddings=True)
    return embeddings.tolist()


def store_chunks(chunk_data: list[dict]) -> int:
    """
    将分块数据存入 Chroma
    chunk_data: [{"chunk": 原文, "questions": [问题列表]}, ...]
    对每个问题做向量化，元数据中保存分块原文
    返回: 入库的向量数量
    """
    collection = get_chroma_collection()

    all_questions = []
    all_embeddings = []
    all_ids = []
    all_metadatas = []

    for item in chunk_data:
        chunk_text = item["chunk"]
        questions = item["questions"]

        for q_idx, question in enumerate(questions):
            doc_id = f"doc_{uuid.uuid4().hex[:12]}"
            all_questions.append(question)
            all_ids.append(doc_id)
            all_metadatas.append({"source_text": chunk_text})

    if not all_questions:
        print("[向量入库] 没有需要入库的数据")
        return 0

    print(f"[向量入库] 正在对 {len(all_questions)} 个问题生成向量...")
    all_embeddings = embed_texts(all_questions)

    collection.add(
        ids=all_ids,
        embeddings=all_embeddings,
        documents=all_questions,
        metadatas=all_metadatas,
    )

    print(f"[向量入库] 成功入库 {len(all_ids)} 条向量记录")
    return len(all_ids)


def query_similar(query_text: str, top_k: int = 3) -> list[dict]:
    """
    对用户问题进行向量化，在 Chroma 中检索最相似的 top_k 条记录
    返回: [{"source_text": 原文, "question": 匹配的问题, "distance": 距离}, ...]
    """
    collection = get_chroma_collection()

    query_embedding = embed_texts([query_text])[0]

    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=top_k,
        include=["documents", "metadatas", "distances"],
    )

    if not results["ids"][0]:
        return []

    retrieved = []
    for i in range(len(results["ids"][0])):
        retrieved.append({
            "source_text": results["metadatas"][0][i].get("source_text", ""),
            "question": results["documents"][0][i],
            "distance": results["distances"][0][i],
        })

    return retrieved


def clear_collection() -> bool:
    """清空向量数据库中的集合"""
    try:
        client = chromadb.PersistentClient(path=CHROMA_PERSIST_DIR)
        client.delete_collection(CHROMA_COLLECTION_NAME)
        print("[向量数据库] 已清空")
        return True
    except Exception as e:
        print(f"[向量数据库] 清空失败: {e}")
        return False


def get_collection_count() -> int:
    """获取当前向量数据库中的记录数"""
    try:
        collection = get_chroma_collection()
        return collection.count()
    except Exception:
        return 0


def get_all_vectors() -> list[dict]:
    """
    从 Chroma 中读取所有向量数据（含 embedding、文档、元数据）
    返回: [{"id", "embedding", "document", "source_text"}, ...]
    """
    collection = get_chroma_collection()
    count = collection.count()
    if count == 0:
        return []

    results = collection.get(
        include=["embeddings", "documents", "metadatas"],
        limit=count,
    )

    vectors = []
    for i in range(len(results["ids"])):
        vectors.append({
            "id": results["ids"][i],
            "embedding": results["embeddings"][i],
            "document": results["documents"][i],
            "source_text": results["metadatas"][i].get("source_text", ""),
        })
    return vectors
