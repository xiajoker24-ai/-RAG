"""
文本分块模块 —— 调用大模型进行语义分块
不使用简单的字符切分，而是利用 LLM 按语义边界划分文本
"""
from openai import OpenAI
from app.config import LLM_API_KEY, LLM_BASE_URL, LLM_MODEL_NAME, CHUNK_MAX_CHARS


def get_llm_client() -> OpenAI:
    """创建兼容 OpenAI 接口的客户端"""
    return OpenAI(api_key=LLM_API_KEY, base_url=LLM_BASE_URL)


def semantic_chunk(full_text: str) -> list[str]:
    """
    对全文进行语义分块
    1. 先将全文按 CHUNK_MAX_CHARS 切成段落
    2. 将每个段落送给大模型，让其按语义边界拆分为若干完整分块
    返回: 分块文本列表
    """
    client = get_llm_client()

    # 先按最大字符数做初步切分，保证不超过模型上下文
    paragraphs = _split_into_paragraphs(full_text, CHUNK_MAX_CHARS)
    print(f"[分块] 全文切为 {len(paragraphs)} 个段落，开始语义分块...")

    all_chunks = []
    for i, para in enumerate(paragraphs):
        print(f"[分块] 正在处理第 {i+1}/{len(paragraphs)} 段...")
        chunks = _llm_chunk(client, para)
        all_chunks.extend(chunks)

    print(f"[分块] 完成，共生成 {len(all_chunks)} 个语义分块")
    return all_chunks


def _split_into_paragraphs(text: str, max_chars: int) -> list[str]:
    """
    将长文本按 max_chars 切分成若干段落
    尽量在空行处切分以保持段落完整性
    """
    if len(text) <= max_chars:
        return [text]

    paragraphs = []
    current = ""
    for line in text.split("\n"):
        if len(current) + len(line) + 1 > max_chars:
            if current.strip():
                paragraphs.append(current.strip())
            current = line
        else:
            current += "\n" + line if current else line

    if current.strip():
        paragraphs.append(current.strip())

    return paragraphs


def _llm_chunk(client: OpenAI, text: str) -> list[str]:
    """
    调用大模型对一段文本进行语义分块
    返回: 该段落内的分块列表
    """
    prompt = f"""你是一个专业的文本分析助手。请对下面的文本进行【语义分块】。

要求：
1. 按照语义完整性将文本拆分为若干独立的片段
2. 每个片段应包含一个完整的话题或信息点
3. 不要遗漏任何内容
4. 每个片段之间用特殊标记 <<<SPLIT>>> 分隔
5. 只输出分块后的文本，不要输出任何解释

原始文本：
{text}"""

    try:
        response = client.chat.completions.create(
            model=LLM_MODEL_NAME,
            messages=[
                {"role": "system", "content": "你是文本分析专家，擅长语义分块。"},
                {"role": "user", "content": prompt},
            ],
            temperature=0.1,
        )
        result = response.choices[0].message.content.strip()
        # 提取思考内容后的实际回复（如果有 <think/> 标签）
        if "</think" in result:
            result = result.split("</think")[-1]
            if ">" in result:
                result = result.split(">", 1)[1]

        chunks = [c.strip() for c in result.split("<<<SPLIT>>>") if c.strip()]
        return chunks if chunks else [text]
    except Exception as e:
        print(f"[分块] 大模型调用失败，回退为原文: {e}")
        return [text]
