from pptx import Presentation
from langchain_core.tools import tool

from tools.path_utils import resolve_output_filepath

MAX_BULLETS_PER_SLIDE = 8


@tool
def create_pptx(title: str, content: str, output_path: str = "") -> str:
    """
    Create a PowerPoint presentation locally.
    Each line in content becomes a bullet point across slides.
    Files are automatically saved directly into 'AI-Backend/outputs'.
    Do NOT ask the user for a path. The output_path parameter is optional.
    """

    try:
        path = resolve_output_filepath(output_path, title, ".pptx")

        presentation = Presentation()

        lines = [line.strip() for line in content.strip().split("\n") if line.strip()]
        chunks = [
            lines[i:i + MAX_BULLETS_PER_SLIDE]
            for i in range(0, len(lines), MAX_BULLETS_PER_SLIDE)
        ] or [[]]

        for slide_idx, chunk in enumerate(chunks, start=1):
            slide = presentation.slides.add_slide(
                presentation.slide_layouts[1]
            )
            slide.shapes.title.text = (
                title if slide_idx == 1 else f"{title} ({slide_idx})"
            )

            text_frame = slide.placeholders[1].text_frame
            text_frame.clear()

            for line in chunk:
                paragraph = text_frame.add_paragraph()
                paragraph.text = line
                paragraph.level = 0

        presentation.save(path)

        return f"DOCUMENT_CREATED:{path.resolve()}"

    except Exception as e:
        return f"Unable to create PowerPoint: {e}"