from docx import Document
from langchain_core.tools import tool

from tools.path_utils import resolve_output_filepath


@tool
def create_docx(title: str, content: str, output_path: str = "") -> str:
    """
    Create a DOCX document locally with a title and text content.
    Files are automatically saved directly into 'AI-Backend/outputs'.
    Do NOT ask the user for a path. The output_path parameter is optional.
    """

    try:
        path = resolve_output_filepath(output_path, title, ".docx")

        document = Document()

        document.add_heading(title, level=1)

        for paragraph in content.split("\n"):
            if paragraph.strip():
                document.add_paragraph(paragraph)

        document.save(path)

        return f"DOCUMENT_CREATED:{path.resolve()}"

    except Exception as e:
        return f"Unable to create DOCX: {e}"