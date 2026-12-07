"""AI provider discovery and chat routing. Network and CLI calls are mocked,
so these tests pass on any computer, with or without models installed."""

import json
import os
import subprocess
import unittest
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import patch
from urllib.error import HTTPError

from src.ai import providers
from src.ai.assistant import AssistantConfigurationError
from web.server import create_app

CONTEXT = {"layout": {"rows": 10, "cols": 10}, "plan": {"finish_tick": 20}}
QUESTION = [{"role": "user", "content": "Add an obstacle at (2, 3)"}]


def http_error(code, message="bad request"):
    return HTTPError("http://x", code, message, {}, BytesIO(json.dumps({"error": {"message": message}}).encode()))


class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        providers.clear_cache()

    @patch.dict(os.environ, {"OPENAI_API_KEY": "sk-secret-value"})
    @patch.object(providers, "_probe_opencode", return_value={"id": "opencode", "group": "opencode", "name": "OpenCode", "available": False, "detail": "", "models": []})
    @patch.object(providers, "_http_json", side_effect=OSError("refused"))
    def test_lists_every_group_and_never_returns_keys(self, _http, _opencode):
        data = providers.discover(refresh=True)
        groups = {p["group"] for p in data["providers"]}
        self.assertEqual(groups, {"local", "opencode", "api"})
        openai = next(p for p in data["providers"] if p["id"] == "openai")
        self.assertTrue(openai["envKey"])
        self.assertNotIn("sk-secret-value", json.dumps(data))
        ollama = next(p for p in data["providers"] if p["id"] == "ollama")
        self.assertFalse(ollama["available"])

    @patch.object(providers, "_http_json", return_value={"models": [{"name": "qwen2.5:3b"}, {"name": "nomic-embed-text"}]})
    def test_ollama_models_skip_embedding_models(self, _http):
        result = providers._probe_ollama()
        self.assertTrue(result["available"])
        self.assertEqual(result["models"], ["qwen2.5:3b"])

    @patch.object(providers, "find_opencode", return_value="opencode")
    @patch.object(providers, "_run")
    def test_opencode_models_come_from_the_cli(self, run, _find):
        run.side_effect = [
            SimpleNamespace(stdout="opencode v2.3.0\n", stderr=""),
            SimpleNamespace(stdout="opencode/free-model\nollama/qwen2.5:3b\nnot a model line\n", stderr=""),
        ]
        result = providers._probe_opencode()
        self.assertEqual(result["models"], ["opencode/free-model", "ollama/qwen2.5:3b"])
        self.assertIn("v2.3.0", result["detail"])


class TextActionTests(unittest.TestCase):
    def test_parses_and_strips_a_valid_action_line(self):
        text, action = providers._text_action('Sure.\nACTION {"name": "add_obstacle", "arguments": {"row": 2, "column": 3}}', 10, 10)
        self.assertEqual(text, "Sure.")
        self.assertEqual(action, {"name": "add_obstacle", "arguments": {"row": 2, "column": 3}})

    def test_rejects_an_action_outside_the_grid(self):
        _text, action = providers._text_action('ACTION {"name": "add_obstacle", "arguments": {"row": 50, "column": 3}}', 10, 10)
        self.assertIsNone(action)

    def test_plain_answers_have_no_action(self):
        text, action = providers._text_action("A* uses a heuristic.", 10, 10)
        self.assertEqual(text, "A* uses a heuristic.")
        self.assertIsNone(action)


class ChatTests(unittest.TestCase):
    def test_tool_call_becomes_a_validated_proposal(self):
        reply = {"choices": [{"message": {"content": "", "tool_calls": [
            {"function": {"name": "add_obstacle", "arguments": '{"row": 2, "column": 3}'}}]}}]}
        with patch.object(providers, "_http_json", return_value=reply):
            result = providers.chat("ollama", "qwen2.5:3b", QUESTION, CONTEXT, 10, 10)
        self.assertEqual(result.action, {"name": "add_obstacle", "arguments": {"row": 2, "column": 3}})

    def test_models_without_tools_fall_back_to_the_text_protocol(self):
        calls = []

        def fake(url, payload=None, headers=None, timeout=None):
            calls.append(payload)
            if "tools" in payload:
                raise http_error(400, "model does not support tools")
            return {"choices": [{"message": {"content": 'OK\nACTION {"name": "plan_route", "arguments": {"pathfinder": "bfs", "optimize": true}}'}}]}

        with patch.object(providers, "_http_json", side_effect=fake):
            result = providers.chat("lmstudio", "local-model", QUESTION, CONTEXT, 10, 10)
        self.assertEqual(len(calls), 2)
        self.assertEqual(result.text, "OK")
        self.assertEqual(result.action["name"], "plan_route")

    @patch.dict(os.environ, {}, clear=True)
    def test_hosted_api_needs_a_key(self):
        with self.assertRaises(AssistantConfigurationError):
            providers.chat("openai", "gpt-4o-mini", QUESTION, CONTEXT, 10, 10)

    def test_key_from_the_request_is_sent_as_a_bearer_token(self):
        seen = {}

        def fake(url, payload=None, headers=None, timeout=None):
            seen.update(url=url, headers=headers)
            return {"choices": [{"message": {"content": "Hello"}}]}

        with patch.object(providers, "_http_json", side_effect=fake):
            providers.chat("groq", "llama", QUESTION, CONTEXT, 10, 10, api_key="gsk-test")
        self.assertEqual(seen["headers"]["Authorization"], "Bearer gsk-test")
        self.assertTrue(seen["url"].startswith("https://api.groq.com/"))

    def test_anthropic_tool_use_becomes_a_proposal(self):
        reply = {"content": [{"type": "text", "text": "Proposed."},
                             {"type": "tool_use", "name": "remove_obstacle", "input": {"row": 1, "column": 1}}]}
        with patch.object(providers, "_http_json", return_value=reply):
            result = providers.chat("anthropic", "claude-sonnet-5-5", QUESTION, CONTEXT, 10, 10, api_key="k")
        self.assertEqual(result.action["name"], "remove_obstacle")

    @patch.object(providers, "find_opencode", return_value="opencode")
    def test_opencode_runs_read_only_in_an_empty_folder(self, _find):
        events = "\n".join(json.dumps(e) for e in [
            {"type": "step_start", "part": {}},
            {"type": "text", "part": {"text": "Done.\nACTION {\"name\": \"add_obstacle\", \"arguments\": {\"row\": 2, \"column\": 3}}"}},
        ])
        with patch.object(providers, "_run", return_value=SimpleNamespace(stdout=events, stderr="")) as run:
            result = providers.chat("opencode", "opencode/free", QUESTION, CONTEXT, 10, 10)
        args = run.call_args.args[0]
        self.assertIn("--agent", args)
        self.assertEqual(args[args.index("--agent") + 1], "plan")
        cwd = run.call_args.kwargs["cwd"]
        self.assertFalse(os.path.exists(cwd))  # temporary folder was removed
        self.assertEqual(result.text, "Done.")
        self.assertEqual(result.action["arguments"], {"row": 2, "column": 3})

    @patch.object(providers, "find_opencode", return_value="opencode")
    def test_opencode_timeout_is_reported(self, _find):
        with patch.object(providers, "_run", side_effect=subprocess.TimeoutExpired("opencode", 1)):
            with self.assertRaises(RuntimeError):
                providers.chat("opencode", "opencode/free", QUESTION, CONTEXT, 10, 10)

    def test_last_message_must_be_from_the_user(self):
        with self.assertRaises(ValueError):
            providers.chat("ollama", "m", [{"role": "assistant", "content": "hi"}], CONTEXT, 10, 10)


class AiEndpointTests(unittest.TestCase):
    def setUp(self):
        self.client = create_app(database_path=":memory:").test_client()

    def test_providers_endpoint(self):
        with patch.object(providers, "discover", return_value={"providers": []}):
            response = self.client.get("/api/ai/providers")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), {"providers": []})

    def test_chat_endpoint_returns_text_and_action(self):
        reply = providers.AssistantReply("Proposed.", {"name": "add_obstacle", "arguments": {"row": 1, "column": 1}})
        with patch.object(providers, "chat", return_value=reply) as chat:
            response = self.client.post("/api/ai/chat", json={
                "provider": "ollama", "model": "m", "messages": QUESTION, "context": CONTEXT})
        self.assertEqual(response.status_code, 200)
        body = response.get_json()
        self.assertEqual(body["text"], "Proposed.")
        self.assertEqual(body["action"]["name"], "add_obstacle")
        self.assertEqual(chat.call_args.args[4:6], (10, 10))

    def test_missing_key_is_a_clear_400(self):
        with patch.dict(os.environ, {}, clear=True):
            response = self.client.post("/api/ai/chat", json={
                "provider": "openai", "model": "gpt-4o-mini", "messages": QUESTION, "context": CONTEXT})
        self.assertEqual(response.status_code, 400)
        self.assertIn("API key", response.get_json()["error"])


if __name__ == "__main__":
    unittest.main()
