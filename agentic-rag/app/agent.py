import operator
import re
from typing import Annotated, TypedDict

from langfuse import observe
from langgraph.graph import END, START, StateGraph

from app import llm, rag, search

GUARD = """You are the gatekeeper of a search engine over AI research papers.
Is the question below about AI, machine learning, language models, retrieval or AI agents?

<question>{question}</question>

Reply with exactly one word: yes or no."""

GRADE = """Question: {question}

{context}

Which of the excerpts above help answer the question?
Reply with only their numbers separated by commas, like: 1, 3
If none of them help, reply with only: none"""

REWRITE = """This search query found nothing useful in a library of AI research papers: {query}
Rewrite it as a short keyword query using the technical terms researchers would use. Reply with only the query."""


class State(TypedDict):
    question: str
    query: str
    in_scope: bool
    docs: list
    rewrites: int
    answer: str
    sources: list
    cost: Annotated[float, operator.add]
    steps: Annotated[list, operator.add]


def guardrail(state):
    reply, cost = llm.chat(GUARD.format(question=state["question"]))
    in_scope = reply.strip().lower().startswith("yes")
    return {"in_scope": in_scope, "query": state["question"], "rewrites": 0, "cost": cost, "steps": [f"guardrail: {reply.strip()}"]}


def retrieve(state):
    docs = search.hybrid(state["query"])
    return {"docs": docs, "steps": [f"retrieve: {state['query']!r} -> {len(docs)} chunks"]}


def grade(state):
    context = "\n\n".join(f"[{n}] {doc['text'][:800]}" for n, doc in enumerate(state["docs"], start=1))
    reply, cost = llm.chat(GRADE.format(question=state["question"], context=context))
    numbers = re.findall(r"\d+", reply)
    keep = [doc for n, doc in enumerate(state["docs"], start=1) if str(n) in numbers]
    return {"docs": keep, "cost": cost, "steps": [f"grade: {reply.strip()} -> kept {len(keep)}"]}


def rewrite(state):
    query, cost = llm.chat(REWRITE.format(query=state["query"]))
    return {"query": query.strip(), "rewrites": state["rewrites"] + 1, "cost": cost, "steps": [f"rewrite: {query.strip()!r}"]}


def generate(state):
    if not state["docs"]:
        return {"answer": "I could not find this in the papers.", "sources": [], "steps": ["generate: no relevant chunks"]}
    text, cost = llm.chat(rag.build_prompt(state["question"], state["docs"]))
    return {"answer": text, "sources": rag.list_sources(state["docs"]), "cost": cost, "steps": ["generate"]}


def refuse(state):
    return {"answer": "I only answer questions about the AI research papers in my library.", "sources": [], "steps": ["refuse"]}


def after_guardrail(state):
    return "retrieve" if state["in_scope"] else "refuse"


def after_grade(state):
    if state["docs"] or state["rewrites"] >= 2:
        return "generate"
    return "rewrite"


builder = StateGraph(State)
for node in (guardrail, retrieve, grade, rewrite, generate, refuse):
    builder.add_node(node)
builder.add_edge(START, "guardrail")
builder.add_conditional_edges("guardrail", after_guardrail)
builder.add_edge("retrieve", "grade")
builder.add_conditional_edges("grade", after_grade)
builder.add_edge("rewrite", "retrieve")
builder.add_edge("generate", END)
builder.add_edge("refuse", END)
graph = builder.compile()


@observe()
def run(question):
    state = graph.invoke({"question": question, "cost": 0, "steps": []})
    return {key: state[key] for key in ("answer", "sources", "cost", "steps")}
