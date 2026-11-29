import io

from markdown_pdf import MarkdownPdf, Section

PDF_CSS = "body { font-family: sans-serif; } h1 { color: #4f46e5; } a { color: #4f46e5; }"


def sources_markdown(sources: list[dict]) -> str:
    return "\n".join(f"{s['id']}. [{s['title']}]({s['url']})" for s in sources)


def to_markdown(result: dict) -> str:
    return f"{result['report']}\n\n## Sources\n\n{sources_markdown(result['sources'])}\n"


def to_pdf(result: dict) -> bytes:
    pdf = MarkdownPdf(toc_level=2)
    pdf.add_section(Section(to_markdown(result)), user_css=PDF_CSS)
    buffer = io.BytesIO()
    pdf.save_bytes(buffer)
    return buffer.getvalue()
