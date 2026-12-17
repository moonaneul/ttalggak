"""Regression checks for adding fixtures to a running development server."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from seed_demo import ApiError, Seed, loopback_url


class SeedResumeTest(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.receipt = Path(directory) / "receipt.json"
        self.review = {"workspaceId": "10", "client": "studio", "developer": "vue"}
        self.completed = {"workspaceId": "11", "client": "shop", "developer": "java"}
        self.state = {
            "tag": "sample", "startedAt": "2026-12-12T00:00:00+00:00", "password": "test", "results": {},
            "status": "READY_CORE", "projects": {"review": self.review, "completed": self.completed},
        }
        self.seed = Seed("http://127.0.0.1:8080", {}, self.receipt, self.state)
        self.client = Mock()
        self.seed.browser = Mock(return_value=self.client)
        self.seed.seed_core = Mock()

    def test_old_server_keeps_completed_projects_and_allows_backfill(self):
        unavailable = ApiError("GET", "/workspaces/10/documents", 404, "RESOURCE_NOT_FOUND")
        self.client.get.side_effect = [{}, unavailable, {}, unavailable]
        self.seed.documents = Mock()
        self.seed.feedback = Mock()

        self.seed.run({})

        receipt = json.loads(self.receipt.read_text())
        self.assertEqual("READY_CORE", receipt["status"])
        self.assertEqual({"documents": "PENDING", "feedback": "PENDING"}, receipt["features"])
        self.seed.documents.assert_not_called()
        self.seed.feedback.assert_not_called()

        self.client.get.side_effect = None
        self.seed.run({})

        receipt = json.loads(self.receipt.read_text())
        self.assertEqual("READY", receipt["status"])
        self.assertNotIn("results", receipt)
        self.assertEqual(self.state["projects"], receipt["projects"])
        self.seed.seed_core.assert_not_called()
        self.seed.documents.assert_called_once_with(self.review)
        self.seed.feedback.assert_called_once_with(self.completed)

    def test_permission_and_database_failures_are_reported(self):
        for status, first_call in ((404, True), (403, False), (500, False)):
            with self.subTest(status=status):
                failure = ApiError("GET", "/workspaces/10", status, "RESOURCE_NOT_FOUND")
                self.client.get.side_effect = [failure] if first_call else [{}, failure]
                with self.assertRaises(ApiError) as error:
                    self.seed.run({})
                self.assertIs(failure, error.exception)

    def test_document_backfill_uploads_to_the_linked_workspace(self):
        self.seed.step = Mock(side_effect=[
            {"documentId": "1"}, {"documentId": "2"}, {}, {"documentId": "3"}, {},
        ])
        hidden = ApiError("GET", "/documents/1/content", 404, "RESOURCE_NOT_FOUND")
        self.client.get.side_effect = [b"criteria", b"delivery", hidden, hidden]

        self.seed.documents(self.review)

        uploads = [call.args for call in self.seed.step.call_args_list if call.args[2] == "POST"]
        self.assertEqual(3, len(uploads))
        self.assertTrue(all(args[3] == "/workspaces/10/documents" for args in uploads))
        self.assertEqual("1", self.review["privateDocumentId"])
        self.assertEqual("2", self.review["sharedDocumentId"])
        self.assertEqual("3", self.review["deliveryDocumentId"])

    def test_team_host_remains_localhost(self):
        self.assertEqual("http://localhost:5173", loopback_url("http://localhost:5173/"))

    def test_rebind_requires_existing_viewer_identity(self):
        self.state.update(baseUrl="http://127.0.0.1:8080",
                          accounts={"viewer": {"memberId": "5", "nickname": "시연 열람"}})
        seed = Seed("http://localhost:5173", {}, self.receipt, self.state)
        with patch("seed_demo.Browser") as browser:
            browser.return_value.get.return_value = {"memberId": "10", "nickname": "시연 열람"}
            with self.assertRaisesRegex(RuntimeError, "계정 ID"):
                seed.rebind()
            self.assertEqual("http://127.0.0.1:8080", self.state["baseUrl"])
            self.assertFalse(self.receipt.exists())
            browser.return_value.get.return_value = {"memberId": "5", "nickname": "시연 열람"}
            seed.rebind()
        self.assertEqual("http://localhost:5173", json.loads(self.receipt.read_text())["baseUrl"])


if __name__ == "__main__":
    unittest.main()
