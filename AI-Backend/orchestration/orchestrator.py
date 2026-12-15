import atexit
from pathlib import Path
import sqlite3
from typing import Annotated, TypedDict

from langchain_core.messages import BaseMessage, ToolMessage
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import StateGraph
from langgraph.graph.message import add_messages

from query_analysis.query_analyzer import QueryAnalysis, analyze_query
from model_routing.model_router import route_model
from model_routing.model_config import MODEL_CONFIG
from model_routing.model_manager import get_model
from agents.agent import build_agent
from tools.image_tool import analyze_image
from verification.verifier import verify_response

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


def _format_user_query(query: str, file_path: str = "") -> str:
    """Include attached file instructions when a local file path is provided."""
    if not file_path:
        return query
    return (
        f"User task:\n{query}\n\n"
        f"Attached local file_path:\n{file_path}\n"
        "The file path is provided; use this to work with the file.\n"
        "Use the appropriate available tool to work with this file."
    )


def _extract_created_files(messages: list[BaseMessage]) -> list[str]:
    """Collect document file paths returned by document-creation tools."""
    created_files = []
    for msg in messages:
        if isinstance(msg, ToolMessage) and isinstance(msg.content, str):
            if msg.content.startswith("DOCUMENT_CREATED:"):
                created_files.append(msg.content.split(":", 1)[1])
    return created_files


def _extract_tools_used(messages: list[BaseMessage]) -> list[str]:
    """Collect unique tool names executed during the agent run in order."""
    seen = set()
    tools_used = []
    for msg in messages:
        if isinstance(msg, ToolMessage) and msg.name and msg.name not in seen:
            seen.add(msg.name)
            tools_used.append(msg.name)
    return tools_used


class AgentState(TypedDict):

    query: str
    file_path: str
    analysis: QueryAnalysis
    model_role: str
    model_name: str
    response: str
    verified: bool
    verification_reason: str
    verification_attempts: int
    messages: Annotated[list[BaseMessage], add_messages]
    created_files: list[str]
    tools_used: list[str]


def analysis_node(state: AgentState):

    file_path = state.get("file_path", "")
    analysis = analyze_query(state["query"], file_path)
    analysis_dict = analysis.model_dump()

    if file_path:
        ext = Path(file_path).suffix.lower()
        if ext in IMAGE_EXTENSIONS:
            analysis_dict["needs_vision"] = True
        else:
            # Vision node only supports raster images; route other files to tool agent.
            analysis_dict["needs_vision"] = False

    return {
        "analysis": analysis_dict
    }


def routing_node(state: AgentState):

    model_role = route_model(state["analysis"])
    model_name = MODEL_CONFIG[model_role]

    return {
        "model_role": model_role,
        "model_name": model_name
    }


def model_node(state: AgentState):

    agent = build_agent(state["model_name"])
    query = _format_user_query(state["query"], state.get("file_path", ""))

    result = agent.invoke({
        "messages": state.get("messages", []) + [{"role": "user", "content": query}]
    })

    created_files = _extract_created_files(result["messages"])
    tools_used = _extract_tools_used(result["messages"])
    response = str(result["messages"][-1].text)

    return {
        "messages": [result["messages"][-1]],
        "response": response,
        "created_files": created_files,
        "tools_used": tools_used
    }

def vision_node(state: AgentState):

    file_path = state["file_path"]

    if not file_path:
        return {
            "response": "No image file was provided.",
            "created_files": [],
            "tools_used": []
        }

    result = analyze_image.invoke({
        "image_path": file_path,
        "question": state["query"]
    })

    return {
        "response": result,
        "created_files": [],
        "tools_used": ["analyze_image"]
    }

def verification_node(state: AgentState):

    llm = get_model("general_model")

    result = verify_response(
        llm,
        state["query"],
        state["response"]
    )

    print(state.get("created_files", []))

    attempts = state.get("verification_attempts", 0) + 1

    return {
        "verified": result["verified"],
        "verification_reason": result["reason"],
        "verification_attempts": attempts
    }


def regeneration_node(state: AgentState):

    agent = build_agent(state["model_name"])
    request_context = _format_user_query(state["query"], state.get("file_path", ""))

    prompt = f"""
The previous response did not pass verification.

{request_context}

Previous response:
{state["response"]}

Verifier feedback:
{state["verification_reason"]}

Generate a corrected response that properly satisfies the user's request.
Do not mention the verification process in your answer.
"""

    result = agent.invoke({
        "messages": state.get("messages", []) + [
            {
                "role": "user",
                "content": prompt
            }
        ]
    })

    created_files = _extract_created_files(result["messages"])
    tools_used = _extract_tools_used(result["messages"])
    response = str(result["messages"][-1].text)

    return {
        "messages": [result["messages"][-1]],
        "response": response,
        "created_files": created_files or state.get("created_files", []),
        "tools_used": tools_used or state.get("tools_used", [])
    }

def build_graph():

    graph = StateGraph(AgentState)

    graph.add_node("analyze", analysis_node)
    graph.add_node("route", routing_node)
    graph.add_node("generate", model_node)
    graph.add_node("vision", vision_node)
    graph.add_node("verify", verification_node)
    graph.add_node("regenerate", regeneration_node)

    graph.set_entry_point("analyze")

    graph.add_edge("analyze", "route")

    def choose_model(state: AgentState):

        if state["model_role"] == "vision_model":
            return "vision"

        return "generate"

    graph.add_conditional_edges(
        "route",
        choose_model,
        {
            "vision": "vision",
            "generate": "generate"
        }
    )

    graph.add_edge("generate", "verify")
    graph.add_edge("vision", "verify")
    graph.add_edge("regenerate", "verify")

    def verification_router(state: AgentState):

        if state["verified"]:
            return "finish"

        if state["verification_attempts"] >= 2:
            return "finish"

        if state["model_role"] == "vision_model":   # vision responses aren't regenerated
            return "finish"

        return "regenerate"

    graph.add_conditional_edges(
        "verify",
        verification_router,
        {
            "finish": "__end__",
            "regenerate": "regenerate"
        }
    )

    db_path = Path(__file__).resolve().parent.parent / "data" / "checkpoints.db"
    db_path.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(
        str(db_path),
        check_same_thread=False
    )
    atexit.register(connection.close)

    checkpointer = SqliteSaver(connection)

    return graph.compile(
        checkpointer=checkpointer
    )