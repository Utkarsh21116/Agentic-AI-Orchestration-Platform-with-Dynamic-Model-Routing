from pathlib import Path

from docx import Document
from langchain_core.tools import tool


@tool
def create_docx(title: str, content: str, output_path: str = "") -> str:
    """
    Create a DOCX document locally with a title and text content.
    Files are automatically saved directly into 'AI-Backend/output'.
    Do NOT ask the user for a path. The output_path parameter is optional.
    """

    try:
        output_dir = Path(__file__).resolve().parent.parent / "output"
        filename = Path(output_path).name if output_path else Path(title).name
        path = Path(filename or "document")
        if path.suffix.lower() != ".docx":
            path = path.with_suffix(".docx")
        output_dir.mkdir(parents=True, exist_ok=True)
        path = output_dir / path.name

        document = Document()

        document.add_heading(title, level=1)

        for paragraph in content.split("\n"):
            if paragraph.strip():
                document.add_paragraph(paragraph)

        document.save(path)

        return f"DOCUMENT_CREATED:{path.resolve()}"

    except Exception as e:
        return f"Unable to create DOCX: {e}"