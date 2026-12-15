from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage, ToolMessage

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from api import routes
from api.app import create_app
from api.rate_limiter import SlidingWindowRateLimiter, chat_rate_limiter
from orchestration.orchestrator import model_node, regeneration_node, vision_node
from tools.path_utils import resolve_allowed_file


class FakeWorkflow:
    def __init__(self, output_file: Path | None = None, error: Exception | None = None):
        self.calls: list[tuple[dict, dict]] = []
        self.output_file = output_file
        self.error = error

    def invoke(self, state: dict, config: dict | None = None) -> dict:
        self.calls.append((state, config or {}))
        if self.error:
            raise self.error
        created = [str(self.output_file)] if self.output_file else []
        return {
            "response": f"Echo: {state['query']}",
            "analysis": {
                "task_type": "general_question",
                "needs_rag": False,
                "needs_vision": False,
                "needs_tools": bool(created),
                "output_format": "pdf" if created else "text",
                "complexity": "low",
            },
            "model_role": "general_model",
            "model_name": "gemini-3.5-flash-lite",
            "verified": True,
            "verification_reason": "PASS",
            "verification_attempts": 1,
            "tools_used": ["create_pdf"] if created else [],
            "created_files": created,
        }


class Phase2ApiTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        root = Path(self.temp_dir.name)
        self.uploads_dir = root / "uploads"
        self.outputs_dir = root / "outputs"
        self.samples_dir = root / "sample_files"
        self.uploads_dir.mkdir()
        self.outputs_dir.mkdir()
        self.samples_dir.mkdir()

        chat_rate_limiter.configure(max_requests=20, window_seconds=3600)
        chat_rate_limiter.reset()

        self.app = create_app()
        self.client = TestClient(self.app)

        self.patchers = [
            patch.object(routes, "UPLOADS_DIR", self.uploads_dir),
            patch.object(routes, "OUTPUT_DIR", self.outputs_dir),
            patch.object(routes, "SAMPLE_FILES_DIR", self.samples_dir),
            patch("tools.path_utils.UPLOADS_DIR", self.uploads_dir),
            patch("tools.path_utils.OUTPUT_DIR", self.outputs_dir),
            patch("tools.path_utils.SAMPLE_FILES_DIR", self.samples_dir),
        ]
        for p in self.patchers:
            p.start()

    def tearDown(self):
        for p in self.patchers:
            p.stop()
        chat_rate_limiter.configure(max_requests=20, window_seconds=3600)
        chat_rate_limiter.reset()
        self.temp_dir.cleanup()

    def test_health_endpoint_key_states(self):
        with patch.object(routes, "resolve_api_key", return_value="secret_key_123"):
            res = self.client.get("/api/health")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["status"], "ok")
        self.assertTrue(data["api_key_configured"])
        self.assertNotIn("secret_key_123", res.text)

        with patch.object(routes, "resolve_api_key", side_effect=ValueError("missing")):
            res_missing = self.client.get("/api/health")
        self.assertEqual(res_missing.status_code, 200)
        self.assertFalse(res_missing.json()["api_key_configured"])

    def test_root_and_spa_static_serving(self):
        missing_dist = Path(self.temp_dir.name) / "missing_dist"
        no_ui_client = TestClient(create_app(frontend_dist=missing_dist))
        res_no_ui = no_ui_client.get("/")
        self.assertEqual(res_no_ui.status_code, 200)
        self.assertEqual(res_no_ui.json()["status"], "ok")

        dist_dir = Path(self.temp_dir.name) / "dist"
        (dist_dir / "assets").mkdir(parents=True)
        (dist_dir / "index.html").write_text("<html><body>Agent UI</body></html>", encoding="utf-8")
        (dist_dir / "assets" / "app.js").write_text("console.log('ok');", encoding="utf-8")

        spa_client = TestClient(create_app(frontend_dist=dist_dir))
        self.assertIn("Agent UI", spa_client.get("/").text)
        self.assertIn("Agent UI", spa_client.get("/threads/abc").text)
        self.assertIn("console.log", spa_client.get("/assets/app.js").text)
        self.assertEqual(spa_client.get("/api/does-not-exist").status_code, 404)

        # Verify built production frontend_dist integrates with default create_app()
        res_built = self.client.get("/")
        self.assertEqual(res_built.status_code, 200)
        self.assertIn("AI Agentic Chatbot", res_built.text)

    def test_chat_success_and_thread_persistence(self):
        pdf_file = self.outputs_dir / "summary.pdf"
        pdf_file.write_bytes(b"%PDF-1.4 sample")
        fake_wf = FakeWorkflow(output_file=pdf_file)

        with (
            patch.object(routes, "resolve_api_key", return_value="test_key"),
            patch.object(routes, "get_workflow", return_value=fake_wf),
        ):
            res = self.client.post("/api/chat", json={"query": "Create a summary PDF"})

        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertTrue(body["thread_id"])
        self.assertEqual(body["response"], "Echo: Create a summary PDF")
        self.assertTrue(body["verified"])
        self.assertEqual(body["tools_used"], ["create_pdf"])
        self.assertEqual(len(body["created_files"]), 1)
        self.assertEqual(body["created_files"][0]["filename"], "summary.pdf")
        self.assertEqual(body["created_files"][0]["download_url"], "/api/download/summary.pdf")

        with (
            patch.object(routes, "resolve_api_key", return_value="test_key"),
            patch.object(routes, "get_workflow", return_value=fake_wf),
        ):
            res2 = self.client.post(
                "/api/chat",
                json={"query": "Follow up", "thread_id": "custom-thread-42"},
            )
        self.assertEqual(res2.status_code, 200)
        self.assertEqual(res2.json()["thread_id"], "custom-thread-42")
        self.assertEqual(fake_wf.calls[-1][1]["configurable"]["thread_id"], "custom-thread-42")

    def test_chat_validation_security_and_error_cases(self):
        # Empty / whitespace query
        self.assertEqual(self.client.post("/api/chat", json={"query": ""}).status_code, 422)
        with patch.object(routes, "resolve_api_key", return_value="test_key"):
            self.assertEqual(self.client.post("/api/chat", json={"query": "   "}).status_code, 422)

        # Missing API key -> 503
        with patch.object(routes, "resolve_api_key", side_effect=ValueError("Missing key")):
            res_key = self.client.post("/api/chat", json={"query": "hi"})
        self.assertEqual(res_key.status_code, 503)

        # Path traversal & missing attachment -> 400 / 404
        with patch.object(routes, "resolve_api_key", return_value="test_key"):
            res_trav = self.client.post("/api/chat", json={"query": "read", "file_path": "../../.env"})
            self.assertEqual(res_trav.status_code, 400)

            res_abs = self.client.post("/api/chat", json={"query": "read", "file_path": str(Path("C:/Windows/win.ini"))})
            self.assertEqual(res_abs.status_code, 400)

            res_missing = self.client.post("/api/chat", json={"query": "read", "file_path": "nope.csv"})
            self.assertEqual(res_missing.status_code, 404)

        # Valid uploaded file passes resolved path into workflow
        csv_file = self.uploads_dir / "students.csv"
        csv_file.write_text("name,score\nA,90\n", encoding="utf-8")
        fake_wf = FakeWorkflow()
        with (
            patch.object(routes, "resolve_api_key", return_value="test_key"),
            patch.object(routes, "get_workflow", return_value=fake_wf),
        ):
            res_ok = self.client.post("/api/chat", json={"query": "analyze", "file_path": "students.csv"})
        self.assertEqual(res_ok.status_code, 200)
        self.assertEqual(Path(fake_wf.calls[0][0]["file_path"]).resolve(), csv_file.resolve())

        # Workflow crash -> 500
        failing_wf = FakeWorkflow(error=RuntimeError("LLM failed"))
        with (
            patch.object(routes, "resolve_api_key", return_value="test_key"),
            patch.object(routes, "get_workflow", return_value=failing_wf),
        ):
            res_err = self.client.post("/api/chat", json={"query": "hi"})
        self.assertEqual(res_err.status_code, 500)

    def test_upload_validation_sanitization_and_indexing(self):
        # Unsupported extension
        res_bad = self.client.post(
            "/api/upload",
            files={"file": ("malware.exe", b"MZ", "application/octet-stream")},
        )
        self.assertEqual(res_bad.status_code, 400)

        # Empty file
        res_empty = self.client.post(
            "/api/upload",
            files={"file": ("empty.txt", b"", "text/plain")},
        )
        self.assertEqual(res_empty.status_code, 400)

        # Oversized file
        with patch.object(routes, "MAX_UPLOAD_BYTES", 5):
            res_big = self.client.post(
                "/api/upload",
                files={"file": ("big.txt", b"123456", "text/plain")},
            )
        self.assertEqual(res_big.status_code, 413)

        # Filename sanitization (directory traversal stripped)
        res_ok = self.client.post(
            "/api/upload",
            files={"file": ("../../notes?.txt", b"hello notes", "text/plain")},
        )
        self.assertEqual(res_ok.status_code, 200)
        self.assertEqual(res_ok.json()["filename"], "notes_.txt")
        self.assertTrue((self.uploads_dir / "notes_.txt").is_file())

        # index=true on non-indexable image -> 400
        res_img_idx = self.client.post(
            "/api/upload?index=true",
            files={"file": ("pic.png", b"\x89PNG", "image/png")},
        )
        self.assertEqual(res_img_idx.status_code, 400)

        # index=true on .txt -> indexes and parses chunks_added
        with (
            patch.object(routes, "resolve_api_key", return_value="test_key"),
            patch.object(routes, "index_document") as mock_idx,
        ):
            mock_idx.invoke.return_value = "Document indexed successfully.\nFile: manual.txt\nChunks added: 4"
            res_idx = self.client.post(
                "/api/upload?index=true",
                files={"file": ("manual.txt", b"SOP content", "text/plain")},
            )
        self.assertEqual(res_idx.status_code, 200)
        self.assertTrue(res_idx.json()["indexed"])
        self.assertEqual(res_idx.json()["chunks_added"], 4)

    def test_index_endpoint(self):
        doc = self.uploads_dir / "policy.txt"
        doc.write_text("Company policy text", encoding="utf-8")
        pic = self.uploads_dir / "diagram.png"
        pic.write_bytes(b"\x89PNG")

        with patch.object(routes, "resolve_api_key", side_effect=ValueError("no key")):
            self.assertEqual(self.client.post("/api/index", json={"filename": "policy.txt"}).status_code, 503)

        with patch.object(routes, "resolve_api_key", return_value="test_key"):
            self.assertEqual(self.client.post("/api/index", json={"filename": "missing.txt"}).status_code, 404)
            self.assertEqual(self.client.post("/api/index", json={"filename": "../policy.txt"}).status_code, 400)
            self.assertEqual(self.client.post("/api/index", json={"filename": "diagram.png"}).status_code, 400)

            with patch.object(routes, "index_document") as mock_idx:
                mock_idx.invoke.return_value = "Document indexed successfully.\nFile: policy.txt\nChunks added: 2"
                res_ok = self.client.post("/api/index", json={"filename": "policy.txt"})
        self.assertEqual(res_ok.status_code, 200)
        self.assertEqual(res_ok.json()["chunks_added"], 2)

    def test_files_listing_and_secure_download(self):
        (self.outputs_dir / "report.pdf").write_bytes(b"%PDF-report")
        (self.uploads_dir / "input.txt").write_text("input", encoding="utf-8")
        (self.samples_dir / "sample.csv").write_text("a,b\n1,2\n", encoding="utf-8")

        res_list = self.client.get("/api/files")
        self.assertEqual(res_list.status_code, 200)
        body = res_list.json()
        self.assertEqual([x["name"] for x in body["outputs"]], ["report.pdf"])
        self.assertEqual(body["outputs"][0]["download_url"], "/api/download/report.pdf")
        self.assertEqual([x["name"] for x in body["uploads"]], ["input.txt"])
        self.assertEqual([x["name"] for x in body["samples"]], ["sample.csv"])

        res_dl = self.client.get("/api/download/report.pdf")
        self.assertEqual(res_dl.status_code, 200)
        self.assertEqual(res_dl.content, b"%PDF-report")

        self.assertEqual(self.client.get("/api/download/nope.pdf").status_code, 404)
        self.assertEqual(self.client.get("/api/download/..report.pdf").status_code, 400)

    def test_rate_limiter_enforced_and_resets(self):
        limiter = SlidingWindowRateLimiter(max_requests=2, window_seconds=60)
        limiter.check("1.2.3.4")
        limiter.check("1.2.3.4")
        with self.assertRaises(Exception) as ctx:
            limiter.check("1.2.3.4")
        self.assertEqual(ctx.exception.status_code, 429)
        self.assertIn("Retry-After", ctx.exception.headers)

        # Endpoint integration with X-Forwarded-For
        chat_rate_limiter.configure(max_requests=1, window_seconds=60)
        chat_rate_limiter.reset()
        fake_wf = FakeWorkflow()
        with (
            patch.object(routes, "resolve_api_key", return_value="test_key"),
            patch.object(routes, "get_workflow", return_value=fake_wf),
        ):
            r1 = self.client.post("/api/chat", json={"query": "first"}, headers={"X-Forwarded-For": "9.9.9.9"})
            r2 = self.client.post("/api/chat", json={"query": "second"}, headers={"X-Forwarded-For": "9.9.9.9"})
            r3 = self.client.post("/api/chat", json={"query": "other ip"}, headers={"X-Forwarded-For": "8.8.8.8"})
        self.assertEqual(r1.status_code, 200)
        self.assertEqual(r2.status_code, 429)
        self.assertEqual(r3.status_code, 200)

    def test_resolve_allowed_file_blocks_traversal(self):
        secret = Path(self.temp_dir.name) / "secret.txt"
        secret.write_text("top secret", encoding="utf-8")
        (self.uploads_dir / "secret.txt").write_text("uploaded", encoding="utf-8")
        with self.assertRaises(ValueError):
            resolve_allowed_file("../secret.txt")

    def test_orchestrator_tracks_tools_used(self):
        class FakeAgent:
            def invoke(self, _):
                return {
                    "messages": [
                        ToolMessage(content="42", name="calculator", tool_call_id="c1"),
                        ToolMessage(content="DOCUMENT_CREATED:/tmp/a.pdf", name="create_pdf", tool_call_id="c2"),
                        ToolMessage(content="ok", name="calculator", tool_call_id="c3"),
                        AIMessage(content=[{"type": "text", "text": "Done"}]),
                    ]
                }

        with patch("orchestration.orchestrator.build_agent", return_value=FakeAgent()):
            out = model_node({"model_name": "gemini-3.5-flash-lite", "query": "calc", "file_path": "", "messages": []})
            self.assertEqual(out["tools_used"], ["calculator", "create_pdf"])

            regen_out = regeneration_node({
                "model_name": "gemini-3.5-flash-lite",
                "query": "calc",
                "file_path": "",
                "messages": [],
                "response": "bad",
                "verification_reason": "FAIL",
                "created_files": [],
                "tools_used": [],
            })
            self.assertEqual(regen_out["tools_used"], ["calculator", "create_pdf"])

        with patch("orchestration.orchestrator.analyze_image") as mock_img:
            mock_img.invoke.return_value = "Chart summary"
            vis_out = vision_node({"query": "read", "file_path": "chart.png"})
            self.assertEqual(vis_out["tools_used"], ["analyze_image"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
