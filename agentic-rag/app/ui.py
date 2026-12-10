import gradio as gr

from app import agent, cache


def respond(message, history):
    result = cache.cached("agent", message, agent.run)
    links = "\n".join(f"{s['n']} [{s['title']}]({s['url']})" for s in result["sources"])
    steps = " → ".join(result["steps"])
    footer = f"*{steps}*\n\n*{result['ms']} ms · ${result['cost']:.5f} · cached: {result['cached']}*"
    return f"{result['answer']}\n\n{links}\n\n{footer}"


demo = gr.ChatInterface(respond, title="Ask arXiv: agentic RAG")
