from langfuse import observe

from app import llm, search

PROMPT = """Answer the question using ONLY the numbered excerpts from arXiv papers below.
Cite the excerpts you use like [1] or [2]. Keep the answer under 150 words.
If the excerpts do not contain the answer, say "I could not find this in the papers."

{context}

Question: {question}"""


def build_prompt(question, docs):
    context = "\n\n".join(f"[{n}] {doc['title']}\n{doc['text']}" for n, doc in enumerate(docs, start=1))
    return PROMPT.format(context=context, question=question)


def list_sources(docs):
    sources = {}
    for n, doc in enumerate(docs, start=1):
        url = f"https://arxiv.org/abs/{doc['arxiv_id']}"
        sources.setdefault(url, {"n": [], "title": doc["title"], "url": url})["n"].append(n)
    return list(sources.values())


@observe()
def answer(question):
    docs = search.hybrid(question)
    text, cost = llm.chat(build_prompt(question, docs))
    return {"answer": text, "sources": list_sources(docs), "cost": cost}
