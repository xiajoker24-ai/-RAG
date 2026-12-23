"""
问题生成模块 —— 对每个文本分块，让大模型生成用户可能提出的问题
"""
from openai import OpenAI
from app.config import LLM_API_KEY, LLM_BASE_URL, LLM_MODEL_NAME, QUESTIONS_PER_CHUNK


def get_llm_client() -> OpenAI:
    """创建兼容 OpenAI 接口的客户端"""
    return OpenAI(api_key=LLM_API_KEY, base_url=LLM_BASE_URL)


def generate_questions(chunk: str, num_questions: int = QUESTIONS_PER_CHUNK) -> list[str]:
    """
    根据一个文本分块，让大模型生成若干用户可能提出的问题
    返回: 问题字符串列表
    """
    client = get_llm_client()

    prompt = f"""请根据以下文本内容，生成 {num_questions} 个用户可能会问的问题。

要求：
1. 问题要自然、真实，符合用户提问习惯
2. 问题必须能通过这段文本内容回答
3. 问题涵盖文本中的不同信息点
4. 每行一个问题，不要编号，不要其他解释

文本内容：
{chunk}"""

    try:
        response = client.chat.completions.create(
            model=LLM_MODEL_NAME,
            messages=[
                {"role": "system", "content": "你是一个教育领域的问答专家，擅长根据内容生成自然的用户问题。"},
                {"role": "user", "content": prompt},
            ],
            temperature=0.7,
        )
        result = response.choices[0].message.content.strip()
        # 提取思考内容后的实际回复
        if "</think" in result:
            result = result.split("</think")[-1]
            if ">" in result:
                result = result.split(">", 1)[1]

        questions = [q.strip().lstrip("0123456789.-、) ") for q in result.split("\n") if q.strip()]
        return questions[:num_questions]
    except Exception as e:
        print(f"[问题生成] 大模型调用失败: {e}")
        return []


def generate_questions_for_chunks(chunks: list[str]) -> list[dict]:
    """
    批量为多个分块生成问题
    返回: [{"chunk": 分块原文, "questions": [问题列表]}, ...]
    """
    results = []
    total = len(chunks)
    for i, chunk in enumerate(chunks):
        print(f"[问题生成] 正在处理第 {i+1}/{total} 个分块...")
        questions = generate_questions(chunk)
        if questions:
            results.append({
                "chunk": chunk,
                "questions": questions,
            })
        else:
            # 如果问题生成失败，用原文的前50字作为伪问题
            results.append({
                "chunk": chunk,
                "questions": [chunk[:50] + "..."],
            })

    total_q = sum(len(r["questions"]) for r in results)
    print(f"[问题生成] 完成！共 {len(results)} 个分块，{total_q} 个问题")
    return results
