from openpyxl import Workbook
from langchain_core.tools import tool

from tools.path_utils import resolve_output_filepath


def _parse_excel_cell(value: str):
    """Convert numeric strings cleanly while keeping text intact."""
    stripped = value.strip()
    if not stripped:
        return ""
    try:
        if "." not in stripped:
            return int(stripped)
        return float(stripped)
    except ValueError:
        return stripped


@tool
def create_excel(title: str, content: str, output_path: str = "") -> str:
    """
    Create an Excel workbook from the provided content.
    Files are automatically saved directly into 'AI-Backend/outputs'.
    Do NOT ask the user for a path. The output_path parameter is optional.

    Content should contain one row per line, with columns separated by '|'.
    Example:
    Month | Sales
    January | 50000
    February | 62000
    March | 71000
    """

    try:
        path = resolve_output_filepath(output_path, title, ".xlsx")

        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "Report"

        sheet["A1"] = title

        rows = [row.strip() for row in content.strip().split("\n") if row.strip()]

        row_number = 2
        for row in rows:
            trimmed = row.strip("|")
            columns = [value.strip() for value in trimmed.split("|")]
            # Skip markdown separator rows like | --- | --- |
            if columns and all(col and set(col) <= {"-", ":"} for col in columns):
                continue

            for column_number, value in enumerate(columns, start=1):
                sheet.cell(
                    row=row_number,
                    column=column_number,
                    value=_parse_excel_cell(value)
                )
            row_number += 1

        workbook.save(path)

        return f"DOCUMENT_CREATED:{path.resolve()}"

    except Exception as e:
        return f"Unable to create Excel file: {e}"