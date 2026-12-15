from pathlib import Path

from pptx import Presentation
from langchain_core.tools import tool


@tool
def create_pptx(title: str, content: str, output_path: str = "") -> str:
    """
    Create a PowerPoint presentation locally.
    Each line in content becomes a bullet point on the slide.
    Files are automatically saved directly into 'AI-Backend/output'.
    Do NOT ask the user for a path. The output_path parameter is optional.
    """

    try:
        output_dir = Path(__file__).resolve().parent.parent / "output"
        filename = Path(output_path).name if output_path else Path(title).name
        path = Path(filename or "document")
        if path.suffix.lower() != ".pptx":
            path = path.with_suffix(".pptx")
        output_dir.mkdir(parents=True, exist_ok=True)
        path = output_dir / path.name

        presentation = Presentation()

        slide = presentation.slides.add_slide(
            presentation.slide_layouts[1]
        )

        slide.shapes.title.text = title

        text_frame = slide.placeholders[1].text_frame
        text_frame.clear()

        for line in content.strip().split("\n"):
            if line.strip():
                paragraph = text_frame.add_paragraph()
                paragraph.text = line.strip()
                paragraph.level = 0

        presentation.save(path)

        return f"DOCUMENT_CREATED:{path.resolve()}"

    except Exception as e:
        return f"Unable to create PowerPoint: {e}"