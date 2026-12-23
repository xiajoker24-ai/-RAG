"""
测试脚本 —— 验证 qwen3-vl-235b-a22b-thinking 模型是否可以正常调用
"""
import sys
import io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

from openai import OpenAI
from app.config import LLM_API_KEY, LLM_BASE_URL, LLM_MODEL_NAME


def test_llm():
    print("=" * 50)
    print("测试大模型连接")
    print(f"  API地址: {LLM_BASE_URL}")
    print(f"  模型名称: {LLM_MODEL_NAME}")
    print(f"  API Key: {LLM_API_KEY[:8]}...{LLM_API_KEY[-4:]}")
    print("=" * 50)

    client = OpenAI(api_key=LLM_API_KEY, base_url=LLM_BASE_URL)

    print("\n正在发送请求...")
    try:
        response = client.chat.completions.create(
            model=LLM_MODEL_NAME,
            messages=[
                {"role": "system", "content": "你是一个有帮助的AI助手。"},
                {"role": "user", "content": "请用一句话介绍湖南财政经济学院。"},
            ],
            temperature=0.7,
        )

        answer = response.choices[0].message.content.strip()

        print("\n[OK] 模型调用成功!\n")
        print(f"模型回复:\n{answer}")
        print(f"\n使用的模型: {response.model}")
        print(f"Token 用量: {response.usage}")

    except Exception as e:
        print(f"\n[FAIL] 模型调用失败: {e}")


if __name__ == "__main__":
    test_llm()
