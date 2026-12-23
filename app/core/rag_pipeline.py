"""
RAG 检索问答模块 —— 完整的 RAG 流程
用户问题 → BGE-3 向量化 → Chroma 相似度检索 → 拼接 Prompt → 大模型生成回答
支持上下文对话功能
"""
from openai import OpenAI
from app.config import (
    LLM_API_KEY, LLM_BASE_URL, LLM_MODEL_NAME,
    RETRIEVE_TOP_K,
)
from app.core.vector_store import query_similar


def get_llm_client() -> OpenAI:
    """创建兼容 OpenAI 接口的客户端"""
    return OpenAI(api_key=LLM_API_KEY, base_url=LLM_BASE_URL)


def ask(question: str, history: list = None) -> dict:
    """
    RAG 问答主流程
    1. 将用户问题向量化
    2. 在 Chroma 中检索最相关的文档片段
    3. 将问题和检索到的内容一起送给大模型
    4. 返回大模型的回答

    参数:
        question: 用户问题
        history: 历史对话列表，格式为 [{"question": "...", "answer": "..."}, ...]

    返回: {"answer": 回答, "sources": [检索到的原文片段], "question": 用户问题}
    """
    print(f"[RAG] 用户提问: {question}")

    # 步骤1: 检索相关文档
    retrieved = query_similar(question, top_k=RETRIEVE_TOP_K)

    if not retrieved:
        return {
            "answer": "抱歉，知识库中暂无相关数据，请先点击「构建知识库」按钮。",
            "sources": [],
            "question": question,
        }

    # 步骤2: 拼接上下文
    context_parts = []
    sources = []
    for i, item in enumerate(retrieved):
        context_parts.append(f"【参考资料{i+1}】\n{item['source_text']}")
        sources.append(item["source_text"])

    context = "\n\n".join(context_parts)

    # 步骤3: 构建 Prompt
    prompt = f"""你是一个专业的问答助手。请根据以下参考资料来回答用户的问题。

要求：
1. 回答必须基于参考资料中的内容，不要编造信息
2. 如果参考资料中没有相关信息，请如实说明
3. 回答要条理清晰、内容完整
4. 使用中文回答

参考资料：
{context}

用户问题：{question}"""

    # 步骤4: 构建消息列表（包含历史对话）
    messages = [
        {"role": "system", "content": "你是湖南财政经济学院的智能问答助手，根据提供的资料准确回答用户问题。"},
    ]

    # 添加历史对话上下文
    if history and len(history) > 0:
        for item in history[-5:]:  # 最多保留最近5轮对话
            messages.append({"role": "user", "content": item["question"]})
            messages.append({"role": "assistant", "content": item["answer"]})

    messages.append({"role": "user", "content": prompt})

    # 步骤5: 调用大模型生成回答
    client = get_llm_client()
    try:
        response = client.chat.completions.create(
            model=LLM_MODEL_NAME,
            messages=messages,
            temperature=0.3,
        )
        answer = response.choices[0].message.content.strip()
        # 提取思考内容后的实际回复
        if "</think" in answer:
            answer = answer.split("</think")[-1]
            if ">" in answer:
                answer = answer.split(">", 1)[1].strip()
    except Exception as e:
        answer = f"大模型调用失败: {e}"

    print(f"[RAG] 回答生成完成，使用了 {len(retrieved)} 条参考资料，历史对话: {len(history) if history else 0} 轮")

    return {
        "answer": answer,
        "sources": sources,
        "question": question,
    }
