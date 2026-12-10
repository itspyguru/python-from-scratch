import os

from langfuse.openai import OpenAI

client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=os.environ["OPENROUTER_API_KEY"])
CHAT_MODEL = "anthropic/claude-haiku-5.5"
EMBED_MODEL = "openai/text-embedding-3-small"


def embed(texts):
    vectors = []
    for start in range(0, len(texts), 100):
        response = client.embeddings.create(model=EMBED_MODEL, input=texts[start:start + 100])
        vectors += [item.embedding for item in response.data]
    return vectors


def chat(prompt):
    response = client.chat.completions.create(
        model=CHAT_MODEL,
        messages=[{"role": "user", "content": prompt}],
        max_tokens=2000,
        extra_body={"reasoning": {"enabled": False}},
    )
    choice = response.choices[0]
    if choice.finish_reason == "length":
        print("WARNING: answer cut off at max_tokens:", response.usage.completion_tokens_details)
    return choice.message.content, response.usage.cost
