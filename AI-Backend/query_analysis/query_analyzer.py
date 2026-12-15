from pathlib import Path
import sys

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from langchain_core.output_parsers import PydanticOutputParser
from pydantic import BaseModel, Field

from model_routing.model_manager import get_model


PROMPT_PATH = BASE_DIR / "prompts" / "query_analyzer.txt"


class QueryAnalysis(BaseModel):
    task_type: str = Field(description="Type of task the user wants to perform")
    needs_rag: bool = Field(description="Whether organizational documents or knowledge base are needed")
    needs_vision: bool = Field(description="Whether images or scanned documents need to be understood")
    needs_tools: bool = Field(description="Whether external/local tools are needed")
    output_format: str = Field(description="Expected output format")
    complexity: str = Field(description="Task complexity: low, medium, or high")


llm = get_model("general_model")
parser = PydanticOutputParser(pydantic_object=QueryAnalysis)
structured_llm = llm | parser


def load_prompt():

    with open(PROMPT_PATH, "r", encoding="utf-8") as file:
        return file.read()


def analyze_query(query: str, file_path: str = ""):

    prompt = load_prompt()
    query_context = query
    if file_path:
        path = Path(file_path)
        query_context = (
            f"{query}\n\n"
            f"Attached file: {path.name} (extension: {path.suffix.lower() or 'none'})"
        )

    formatted_prompt = (
        f"{prompt.format(query=query_context)}\n\n"
        f"{parser.get_format_instructions()}"
    )

    response = structured_llm.invoke(formatted_prompt)

    return response