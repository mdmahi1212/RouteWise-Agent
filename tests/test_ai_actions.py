"""The assistant's action set: validation, several actions per reply, and
files attached to a message. Network and CLI calls are mocked."""

import base64
import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from src.ai import actions, providers
from web.server import create_app

CONTEXT = {"layout": {"rows": 10, "cols": 10}}
PNG = base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"\x00" * 32).decode()


def ask(text, attachments=None):
    message = {"role": "user", "content": text}
    if attachments:
        message["attachments"] = attachments
    return [message]


class ValidationTests(unittest.TestCase):
    def test_every_action_has_a_tool_definition(self):
        names = {t["function"]["name"] for t in actions.tool_definitions()}
        self.assertEqual(names, set(actions.ACTIONS) - {"add_obstacle", "remove_obstacle"})
        self.assertIn("fill_rect(item: shelf|obstacle", actions.catalogue())

    def test_valid_actions_are_cleaned(self):
        self.assertEqual(actions.validate("place", {"item": "pickup", "cells": [[1, 2], (3, 4)]}, 10, 10),
                         {"name": "place", "arguments": {"item": "pickup", "cells": [[1, 2], [3, 4]]}})
        self.assertEqual(actions.validate("new_layout", '{"preset": "fleet", "size": 25}', 10, 10)["arguments"],
                         {"preset": "fleet", "size": 25})
        self.assertEqual(actions.validate("get_status", None, 10, 10), {"name": "get_status", "arguments": {}})

    def test_bad_actions_are_refused(self):
        bad = [
            ("delete_everything", {}),
            ("place", {"item": "lava", "cells": [[1, 1]]}),
            ("place", {"item": "shelf", "cells": [[10, 1]]}),
            ("place", {"item": "shelf", "cells": []}),
            ("place", {"item": "shelf", "cells": [[1, 1]], "script": "x"}),
            ("set_grid_size", {"size": 200}),
            ("set_speed", {"tiles_per_second": 50}),
            ("set_two_opt", {"enabled": "yes"}),
            ("fill_rect", {"item": "shelf", "top": 5, "left": 0, "bottom": 2, "right": 3}),
            ("compare", {"mode": "algorithms", "algorithms": ["bfs", "bfs"]}),
            ("follow_robot", {"robot": 9}),
            ("open_tab", {"tab": "settings"}),
        ]
        for name, args in bad:
            with self.subTest(name=name, args=args), self.assertRaises(ValueError):
                actions.validate(name, args, 10, 10)

    def test_validate_many_keeps_good_actions_and_reports_bad_ones(self):
        good, errors = actions.validate_many(
            [("new_layout", {"preset": "aisles"}), ("place", {"item": "x", "cells": [[0, 0]]}), ("plan_route", {"play": True})], 10, 10)
        self.assertEqual([a["name"] for a in good], ["new_layout", "plan_route"])
        self.assertEqual(len(errors), 1)
        self.assertTrue(errors[0].startswith("place:"))

    def test_too_many_actions_are_cut(self):
        good, _ = actions.validate_many([("get_status", {})] * 40, 10, 10)
        self.assertEqual(len(good), actions.MAX_ACTIONS)


class MultiActionTests(unittest.TestCase):
    def test_several_tool_calls_become_several_actions(self):
        reply = {"choices": [{"message": {"content": "Building it.", "tool_calls": [
            {"function": {"name": "new_layout", "arguments": '{"preset": "fleet"}'}},
            {"function": {"name": "fill_rect", "arguments": '{"item": "obstacle", "top": 2, "left": 2, "bottom": 2, "right": 6}'}},
            {"function": {"name": "plan_route", "arguments": '{"pathfinder": "astar", "play": true}'}},
        ]}}]}
        with patch.object(providers, "_http_json", return_value=reply):
            result = providers.chat("ollama", "m", ask("build it"), CONTEXT, 10, 10)
        self.assertEqual([a["name"] for a in result.actions], ["new_layout", "fill_rect", "plan_route"])
        self.assertEqual(result.action["name"], "new_layout")

    def test_several_text_action_lines(self):
        text = ('Sure.\nACTION {"name": "set_view", "arguments": {"view": "2d"}}\n'
                'ACTION {"name": "follow_robot", "arguments": {"robot": 2}}\n'
                'ACTION {"name": "place", "arguments": {"item": "shelf", "cells": [[99, 99]]}}')
        cleaned, found, errors = providers._text_actions(text, 10, 10)
        self.assertEqual(cleaned, "Sure.")
        self.assertEqual([a["name"] for a in found], ["set_view", "follow_robot"])
        self.assertEqual(len(errors), 1)

    def test_endpoint_returns_every_action_and_error(self):
        reply = providers.AssistantReply("Ok.", actions=[{"name": "get_status", "arguments": {}},
                                                         {"name": "open_tab", "arguments": {"tab": "bench"}}],
                                         errors=["place: bad"])
        client = create_app(database_path=":memory:").test_client()
        with patch.object(providers, "chat", return_value=reply):
            body = client.post("/api/ai/chat", json={"provider": "ollama", "model": "m",
                                                     "messages": ask("go"), "context": CONTEXT}).get_json()
        self.assertEqual([a["name"] for a in body["actions"]], ["get_status", "open_tab"])
        self.assertEqual(body["action"]["name"], "get_status")
        self.assertEqual(body["errors"], ["place: bad"])


class AttachmentTests(unittest.TestCase):
    IMAGE = {"name": "floor.png", "type": "image/png", "kind": "image", "data": PNG}
    TEXT = {"name": "orders.csv", "type": "text/csv", "kind": "text", "text": "id,row,col\nP1,2,3"}

    def test_text_files_are_added_to_the_last_message(self):
        _, messages, images = providers._context_messages(ask("Use these orders", [self.TEXT]), CONTEXT)
        self.assertIn("orders.csv", messages[-1]["content"])
        self.assertIn("P1,2,3", messages[-1]["content"])
        self.assertEqual(images, [])

    def test_bad_attachments_are_refused(self):
        for bad in ([{"name": "x.bmp", "type": "image/bmp", "kind": "image", "data": PNG}],
                    [{"name": "x.png", "type": "image/png", "kind": "image", "data": "not base64!"}],
                    [self.TEXT] * 7):
            with self.subTest(bad=bad[0]["name"]), self.assertRaises(ValueError):
                providers._context_messages(ask("look", bad), CONTEXT)

    def test_images_go_to_openai_compatible_models_as_data_urls(self):
        seen = []
        with patch.object(providers, "_http_json", side_effect=lambda url, payload=None, *a, **kw: seen.append(payload) or
                          {"choices": [{"message": {"content": "A floor plan."}}]}):
            providers.chat("ollama", "llava", ask("What is this?", [self.IMAGE]), CONTEXT, 10, 10)
        sent = json.dumps(seen[0])
        self.assertIn("data:image/png;base64," + PNG, sent)

    def test_images_go_to_anthropic_as_base64_blocks(self):
        seen = []
        with patch.object(providers, "_http_json", side_effect=lambda url, payload=None, *a, **kw: seen.append(payload) or
                          {"content": [{"type": "text", "text": "A floor plan."}]}):
            providers.chat("anthropic", "claude-sonnet-5-5", ask("What is this?", [self.IMAGE]), CONTEXT, 10, 10, api_key="k")
        blocks = seen[0]["messages"][-1]["content"]
        image = next(b for b in blocks if b["type"] == "image")
        self.assertEqual(image["source"], {"type": "base64", "media_type": "image/png", "data": PNG})

    @patch.object(providers, "find_opencode", return_value="opencode")
    def test_images_go_to_opencode_as_files(self, _find):
        events = json.dumps({"type": "text", "part": {"text": "A floor plan."}})
        with patch.object(providers, "_run", return_value=SimpleNamespace(stdout=events, stderr="")) as run:
            providers.chat("opencode", "opencode/free", ask("What is this?", [self.IMAGE]), CONTEXT, 10, 10)
        args = run.call_args.args[0]
        self.assertIn("-f", args)
        self.assertTrue(args[args.index("-f") + 1].endswith(".png"))


if __name__ == "__main__":
    unittest.main()
