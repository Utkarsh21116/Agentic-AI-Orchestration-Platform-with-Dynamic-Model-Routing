import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from langchain_core.messages import AIMessage, ToolMessage
from openpyxl import load_workbook
from pptx import Presentation

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from orchestration.orchestrator import (
    _extract_created_files,
    _format_user_query,
    analysis_node,
    regeneration_node,
    verification_node,
    vision_node,
)
from query_analysis.query_analyzer import QueryAnalysis, analyze_query
from rag.retriever import VECTOR_DB_PATH as RETRIEVER_DB_PATH
from rag.vector_store import VECTOR_DB_PATH as STORE_DB_PATH
from tools.document_tool import create_docx
from tools.excel_tool import create_excel
from tools.image_tool import analyze_image
from tools.index_tool import VECTOR_DB_PATH as INDEX_DB_PATH
from tools.path_utils import OUTPUT_DIR, VECTOR_DB_PATH, resolve_output_filepath, sanitize_filename
from tools.pdf_tool import create_pdf
from tools.pptx_tool import create_pptx
from verification.verifier import verify_response


class Phase1Tests(unittest.TestCase):
    def setUp(self):
        self.created_paths: list[Path] = []

    def tearDown(self):
        for p in self.created_paths:
            if p.exists():
                p.unlink()

    def test_vector_db_path_is_absolute_and_shared(self):
        expected = (BACKEND_DIR / "vector_db" / "faiss_index").resolve()
        self.assertEqual(VECTOR_DB_PATH.resolve(), expected)
        self.assertEqual(RETRIEVER_DB_PATH.resolve(), expected)
        self.assertEqual(STORE_DB_PATH.resolve(), expected)
        self.assertEqual(INDEX_DB_PATH.resolve(), expected)

        old_cwd = Path.cwd()
        try:
            os.chdir(BACKEND_DIR.parent)
            self.assertEqual(RETRIEVER_DB_PATH.resolve(), expected)
        finally:
            os.chdir(old_cwd)

    def test_sanitize_and_resolve_output_filepath(self):
        self.assertEqual(sanitize_filename("../../secret?.pdf"), "secret_.pdf")
        self.assertEqual(sanitize_filename(".."), "document")
        resolved = resolve_output_filepath("", "Q4 R&D: Sales/Revenue?", ".pdf")
        self.assertEqual(resolved.parent.resolve(), OUTPUT_DIR.resolve())
        self.assertEqual(resolved.suffix, ".pdf")
        self.assertNotIn(":", resolved.name)
        self.assertNotIn("?", resolved.name)

    def test_create_pdf_escapes_xml_chars(self):
        res = create_pdf.invoke({
            "title": "Q4 R&D: x < 5 & y > 2?",
            "content": "Profit & Loss\n1 < 2 and 3 > 1\nNormal line",
        })
        self.assertTrue(res.startswith("DOCUMENT_CREATED:"), res)
        pdf_path = Path(res.split(":", 1)[1])
        self.created_paths.append(pdf_path)
        self.assertTrue(pdf_path.exists())
        self.assertGreater(pdf_path.stat().st_size, 0)

    def test_create_excel_strips_markdown_separators_and_parses_numbers(self):
        res = create_excel.invoke({
            "title": "Test_Sales_Phase1",
            "content": "| Month | Sales | Rate |\n| --- | --- | :---: |\n| Jan | 500 | 12.5 |",
        })
        self.assertTrue(res.startswith("DOCUMENT_CREATED:"), res)
        xlsx_path = Path(res.split(":", 1)[1])
        self.created_paths.append(xlsx_path)

        wb = load_workbook(xlsx_path)
        ws = wb.active
        self.assertEqual(ws["A2"].value, "Month")
        self.assertEqual(ws["A3"].value, "Jan")
        self.assertEqual(ws["B3"].value, 500)
        self.assertEqual(ws["C3"].value, 12.5)

    def test_create_pptx_paginates_long_bullets(self):
        bullets = "\n".join(f"Point {i}" for i in range(1, 13))
        res = create_pptx.invoke({
            "title": "Phase1_Deck",
            "content": bullets,
        })
        self.assertTrue(res.startswith("DOCUMENT_CREATED:"), res)
        pptx_path = Path(res.split(":", 1)[1])
        self.created_paths.append(pptx_path)

        prs = Presentation(str(pptx_path))
        self.assertEqual(len(prs.slides), 2)

    def test_create_docx_safe_filename(self):
        res = create_docx.invoke({
            "title": "Phase1: Brief?",
            "content": "Line 1\nLine 2",
        })
        self.assertTrue(res.startswith("DOCUMENT_CREATED:"), res)
        docx_path = Path(res.split(":", 1)[1])
        self.created_paths.append(docx_path)
        self.assertTrue(docx_path.exists())

    def test_image_tool_rejects_non_image_extension(self):
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
            tmp.write(b"%PDF-1.4")
            tmp_path = Path(tmp.name)
        try:
            res = analyze_image.invoke({"image_path": str(tmp_path), "question": "Read this"})
            self.assertIn("Unsupported image format", res)
        finally:
            tmp_path.unlink(missing_ok=True)

    def test_analyze_query_includes_attached_file_metadata(self):
        captured = {}

        class FakeStructured:
            def invoke(self, prompt_text):
                captured["prompt"] = prompt_text
                return QueryAnalysis(
                    task_type="image_analysis",
                    needs_rag=False,
                    needs_vision=True,
                    needs_tools=False,
                    output_format="text",
                    complexity="low",
                )

        with patch("query_analysis.query_analyzer.structured_llm", FakeStructured()):
            res = analyze_query("Explain this", "sample_files/output2.png")
            self.assertTrue(res.needs_vision)
            self.assertIn("Attached file: output2.png", captured["prompt"])
            self.assertIn(".png", captured["prompt"])

    def test_analysis_node_enforces_vision_by_extension(self):
        fake_non_vision = QueryAnalysis(
            task_type="general_question",
            needs_rag=False,
            needs_vision=False,
            needs_tools=False,
            output_format="text",
            complexity="low",
        )
        with patch("orchestration.orchestrator.analyze_query", return_value=fake_non_vision):
            out = analysis_node({"query": "describe this", "file_path": "pic.png"})
            self.assertTrue(out["analysis"]["needs_vision"])

        fake_wrong_vision = QueryAnalysis(
            task_type="document_analysis",
            needs_rag=False,
            needs_vision=True,
            needs_tools=True,
            output_format="text",
            complexity="medium",
        )
        with patch("orchestration.orchestrator.analyze_query", return_value=fake_wrong_vision):
            out = analysis_node({"query": "summarize", "file_path": "report.pdf"})
            self.assertFalse(out["analysis"]["needs_vision"])

    def test_vision_node_and_verification_node(self):
        out_empty = vision_node({"query": "hi", "file_path": ""})
        self.assertEqual(out_empty["created_files"], [])

        with patch("orchestration.orchestrator.analyze_image") as mock_img:
            mock_img.invoke.return_value = "A diagram"
            out_img = vision_node({"query": "what is this", "file_path": "pic.png"})
            self.assertEqual(out_img["response"], "A diagram")
            self.assertEqual(out_img["created_files"], [])

        fake_llm = type("FakeLLM", (), {
            "invoke": lambda self, _: AIMessage(content=[{"type": "text", "text": "PASS"}])
        })()
        from langchain_core.runnables import RunnableLambda
        with patch("orchestration.orchestrator.get_model", return_value=RunnableLambda(lambda _: AIMessage(content=[{"type": "text", "text": "PASS"}]))):
            v_out = verification_node({"query": "hi", "response": "hello", "verification_attempts": 0})
            self.assertTrue(v_out["verified"])
            self.assertEqual(v_out["verification_attempts"], 1)

    def test_regeneration_node_preserves_history_file_and_created_files(self):
        captured = {}

        class FakeAgent:
            def invoke(self, payload):
                captured["messages"] = payload["messages"]
                return {
                    "messages": [
                        ToolMessage(content="DOCUMENT_CREATED:/tmp/out.pdf", tool_call_id="1"),
                        AIMessage(content=[{"type": "text", "text": "Corrected answer"}]),
                    ]
                }

        with patch("orchestration.orchestrator.build_agent", return_value=FakeAgent()):
            out = regeneration_node({
                "model_name": "gemini-3.5-flash-lite",
                "query": "Make PDF",
                "file_path": "data.csv",
                "messages": [AIMessage(content="Prior turn")],
                "response": "Bad answer",
                "verification_reason": "FAIL: missing file",
                "created_files": [],
            })

        self.assertEqual(out["response"], "Corrected answer")
        self.assertEqual(out["created_files"], ["/tmp/out.pdf"])
        self.assertEqual(len(captured["messages"]), 2)
        self.assertIn("data.csv", captured["messages"][-1]["content"])

    def test_helpers(self):
        self.assertEqual(_format_user_query("hi", ""), "hi")
        self.assertIn("Attached local file_path", _format_user_query("hi", "a.csv"))
        files = _extract_created_files([ToolMessage(content="DOCUMENT_CREATED:x.docx", tool_call_id="t1")])
        self.assertEqual(files, ["x.docx"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
