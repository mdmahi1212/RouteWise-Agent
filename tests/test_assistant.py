import base64
import io
import json
import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from urllib.error import URLError

from src.ai.assistant import (
    AssistantConfigurationError,
    AssistantImage,
    OllamaAssistant,
    OpenAIAssistant,
    create_assistant,
)


class AssistantActionValidationTests(unittest.TestCase):
    def test_validates_obstacle_action_and_bounds(self):
        action = OpenAIAssistant.validate_action(
            "add_obstacle",
            json.dumps({"row": 2, "column": 3}),
            rows=5,
            columns=6,
        )
        self.assertEqual(
            action,
            {"name": "add_obstacle", "arguments": {"row": 2, "column": 3}},
        )

        with self.assertRaises(ValueError):
            OpenAIAssistant.validate_action(
                "add_obstacle",
                json.dumps({"row": 5, "column": 0}),
                rows=5,
                columns=6,
            )

    def test_rejects_malformed_or_unsupported_actions(self):
        with self.assertRaises(ValueError):
            OpenAIAssistant.validate_action(
                "plan_route",
                json.dumps({"pathfinder": "heapq", "optimize": False}),
                rows=5,
                columns=5,
            )

        self.assertIsNone(
            OpenAIAssistant.validate_action(
                "run_shell",
                "{}",
                rows=5,
                columns=5,
            )
        )

    def test_requires_api_key_without_making_a_request(self):
        assistant = OpenAIAssistant(api_key="")
        with self.assertRaises(AssistantConfigurationError):
            assistant.respond([], {}, rows=5, columns=5)


class AssistantResponseTests(unittest.TestCase):
    def test_tool_call_is_returned_as_proposal_not_executed(self):
        tool_call = SimpleNamespace(
            function=SimpleNamespace(
                name="remove_obstacle",
                arguments='{"row": 1, "column": 2}',
            )
        )
        message = SimpleNamespace(
            content="I can unblock row 1, column 2.",
            tool_calls=[tool_call],
        )
        response = SimpleNamespace(
            choices=[SimpleNamespace(message=message)]
        )

        class FakeCompletions:
            def create(self, **kwargs):
                return response

        fake_client = SimpleNamespace(
            chat=SimpleNamespace(
                completions=FakeCompletions(),
            )
        )
        assistant = OpenAIAssistant(client=fake_client)

        reply = assistant.respond(
            [{"role": "user", "content": "Unblock that cell."}],
            {"robot_position": [0, 0]},
            rows=5,
            columns=5,
        )

        self.assertEqual(reply.action["name"], "remove_obstacle")
        self.assertEqual(reply.action["arguments"], {"row": 1, "column": 2})
        self.assertIn("unblock", reply.text)

    def test_image_question_sends_multimodal_content(self):
        message = SimpleNamespace(
            content="The image shows a warehouse aisle.",
            tool_calls=[],
        )
        response = SimpleNamespace(
            choices=[SimpleNamespace(message=message)]
        )

        class FakeCompletions:
            request = None

            def create(self, **kwargs):
                self.request = kwargs
                return response

        completions = FakeCompletions()
        fake_client = SimpleNamespace(
            chat=SimpleNamespace(completions=completions)
        )
        assistant = OpenAIAssistant(client=fake_client)
        image = AssistantImage(
            name="warehouse.png",
            mime_type="image/png",
            data=b"test-image",
        )

        reply = assistant.respond(
            [
                {
                    "role": "user",
                    "content": "What is in this picture?",
                    "images": [image],
                }
            ],
            {},
            rows=5,
            columns=5,
        )

        self.assertEqual(reply.text, "The image shows a warehouse aisle.")
        image_message = completions.request["messages"][-1]
        self.assertEqual(image_message["role"], "user")
        self.assertEqual(
            image_message["content"][0],
            {"type": "text", "text": "What is in this picture?"},
        )
        self.assertTrue(
            image_message["content"][1]["image_url"]["url"].startswith(
                "data:image/png;base64,"
            )
        )

    def test_rejects_unsupported_image_before_api_request(self):
        class FakeCompletions:
            request = None

            def create(self, **kwargs):
                self.request = kwargs
                return None

        completions = FakeCompletions()
        assistant = OpenAIAssistant(
            client=SimpleNamespace(
                chat=SimpleNamespace(completions=completions)
            )
        )

        with self.assertRaisesRegex(ValueError, "format is not supported"):
            assistant.respond(
                [
                    {
                        "role": "user",
                        "content": "What is this?",
                        "images": [
                            AssistantImage(
                                name="image.gif",
                                mime_type="image/gif",
                                data=b"test-image",
                            )
                        ],
                    }
                ],
                {},
                rows=5,
                columns=5,
            )

        self.assertIsNone(completions.request)


class OllamaAssistantTests(unittest.TestCase):
    def test_local_ollama_is_the_default_provider(self):
        with patch.dict(os.environ):
            os.environ.pop("ROUTEWISE_AI_PROVIDER", None)
            self.assertIsInstance(create_assistant(), OllamaAssistant)

    @patch.dict(
        os.environ,
        {
            "ROUTEWISE_AI_PROVIDER": "openai",
            "OPENAI_API_KEY": "test-key",
        },
    )
    def test_openai_remains_an_optional_provider(self):
        self.assertIsInstance(create_assistant(), OpenAIAssistant)

    @patch("src.ai.assistant.urlopen")
    def test_sends_image_to_local_model(self, urlopen_mock):
        urlopen_mock.return_value = io.BytesIO(
            json.dumps(
                {
                    "message": {
                        "role": "assistant",
                        "content": "The picture shows a warehouse aisle.",
                    }
                }
            ).encode("utf-8")
        )
        assistant = OllamaAssistant()
        image = AssistantImage(
            name="warehouse.png",
            mime_type="image/png",
            data=b"test-image",
        )

        reply = assistant.respond(
            [
                {
                    "role": "user",
                    "content": "What is in this picture?",
                    "images": [image],
                }
            ],
            {},
            rows=5,
            columns=5,
        )

        sent_request = urlopen_mock.call_args.args[0]
        request_body = json.loads(sent_request.data)
        self.assertEqual(reply.text, "The picture shows a warehouse aisle.")
        self.assertEqual(sent_request.full_url, "http://localhost:11434/api/chat")
        self.assertEqual(request_body["model"], "qwen2.5vl:3b")
        self.assertFalse(request_body["stream"])
        self.assertEqual(
            request_body["messages"][-1]["images"],
            [base64.b64encode(b"test-image").decode("ascii")],
        )

    @patch("src.ai.assistant.urlopen")
    def test_local_tool_call_becomes_validated_action_proposal(self, urlopen_mock):
        urlopen_mock.return_value = io.BytesIO(
            json.dumps(
                {
                    "message": {
                        "role": "assistant",
                        "content": "",
                        "tool_calls": [
                            {
                                "function": {
                                    "name": "add_obstacle",
                                    "arguments": {"row": 2, "column": 3},
                                }
                            }
                        ],
                    }
                }
            ).encode("utf-8")
        )

        reply = OllamaAssistant().respond(
            [{"role": "user", "content": "Block row 2 column 3."}],
            {},
            rows=5,
            columns=5,
        )

        self.assertEqual(
            reply.action,
            {
                "name": "add_obstacle",
                "arguments": {"row": 2, "column": 3},
            },
        )

    @patch("src.ai.assistant.urlopen", side_effect=URLError("refused"))
    def test_reports_when_local_ollama_is_unavailable(self, _urlopen_mock):
        with self.assertRaisesRegex(RuntimeError, "Install and start Ollama"):
            OllamaAssistant().respond(
                [{"role": "user", "content": "Hello"}],
                {},
                rows=5,
                columns=5,
            )


if __name__ == "__main__":
    unittest.main()
