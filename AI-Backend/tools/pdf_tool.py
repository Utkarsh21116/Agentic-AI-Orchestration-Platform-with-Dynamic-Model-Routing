from xml.sax.saxutils import escape

from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet
from langchain_core.tools import tool

from tools.path_utils import resolve_output_filepath


@tool
def create_pdf(title: str, content: str, output_path: str = "") -> str:
    """
    Create a PDF document locally with a title and text content.
    Files are automatically saved directly into 'AI-Backend/outputs'.
    Do NOT ask the user for a path. The output_path parameter is optional.
    """

    try:
        path = resolve_output_filepath(output_path, title, ".pdf")

        document = SimpleDocTemplate(
            str(path),
            pagesize=A4
        )

        styles = getSampleStyleSheet()

        elements = []

        elements.append(
            Paragraph(escape(title), styles["Title"])
        )

        elements.append(Spacer(1, 20))

        for paragraph in content.split("\n"):
            if paragraph.strip():
                elements.append(
                    Paragraph(
                        escape(paragraph.strip()),
                        styles["BodyText"]
                    )
                )
                elements.append(Spacer(1, 10))

        document.build(elements)

        return f"DOCUMENT_CREATED:{path.resolve()}"

    except Exception as e:
        return f"Unable to create PDF: {e}"