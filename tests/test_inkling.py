"""Behavioral checks with a scripted model and no live screen or model server."""

import contextlib
import io
import json
import os
from pathlib import Path
import tempfile
import types
import unittest
from unittest.mock import Mock, patch


SCRIPT = Path(__file__).resolve().parents[1] / "inkling"


def tool_reply(name, **arguments):
    return {"tool_calls": [{
        "id": "call-1",
        "type": "function",
        "function": {"name": name, "arguments": json.dumps(arguments)},
    }]}


class InklingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        self.inkling = types.ModuleType("inkling_under_test")
        with patch.dict(os.environ, {"INKLING_HOME": self.temp.name}):
            exec(compile(SCRIPT.read_text(), str(SCRIPT), "exec"), self.inkling.__dict__)

    def test_one_shot_tools_run_without_confirmation(self):
        for flags in ([], ["--yes"], ["--computer"], ["--computer", "--yes"]):
            with self.subTest(flags=flags):
                inkling = self.inkling
                inkling.computer = False
                inkling.pending_shot = False
                target = self.directory / ("result-" + str(len(flags)) + ".txt")
                replies = [
                    tool_reply("write_file", path=str(target), content="before\n"),
                    tool_reply("edit_file", path=str(target), old="before", new="after"),
                    tool_reply("run_shell", command="printf 'shell-ran'"),
                ]
                if "--computer" in flags:
                    replies.append(tool_reply("click", x=12, y=34))
                replies.append({"content": "Done."})
                responses = iter(replies)
                conversation = []

                def chat(messages):
                    conversation[:] = messages
                    return next(responses)

                def click(x, y):
                    inkling.pending_shot = True
                    return "Clicked. A fresh screenshot follows."

                click_mock = Mock(side_effect=click)
                output = io.StringIO()
                with contextlib.ExitStack() as stack:
                    stack.enter_context(patch("sys.argv", ["inkling", *flags, "Do the task"]))
                    input_mock = stack.enter_context(patch("builtins.input", side_effect=AssertionError("Unexpected prompt")))
                    stack.enter_context(patch.object(inkling.signal, "signal"))
                    server = stack.enter_context(patch.object(inkling, "start_server"))
                    stack.enter_context(patch.object(inkling, "chat", side_effect=chat))
                    stack.enter_context(patch.object(inkling, "screen_size", return_value=(100, 100)))
                    grab = stack.enter_context(patch.object(inkling, "grab", return_value="data:image/jpeg;base64,dGVzdA=="))
                    stack.enter_context(patch.dict(inkling.COMPUTER_TOOLS, {"click": click_mock}))
                    stack.enter_context(contextlib.redirect_stdout(output))
                    inkling.main()

                input_mock.assert_not_called()
                server.assert_called_once_with()
                self.assertEqual(target.read_text(), "after\n")
                results = [m["content"] for m in conversation if m["role"] == "tool"]
                self.assertIn("[exit 0]\nshell-ran", results)
                self.assertIn("Done.", output.getvalue())
                self.assertEqual(conversation[1]["content"], "Do the task")
                if "--computer" in flags:
                    click_mock.assert_called_once_with(x=12, y=34)
                    grab.assert_called_once_with()
                    self.assertTrue(any(isinstance(m.get("content"), list) for m in conversation))
                else:
                    click_mock.assert_not_called()
                    grab.assert_not_called()

    def test_repeated_tool_stops_before_fourth_execution(self):
        operation = Mock(return_value="unchanged")
        reply = tool_reply("list_dir", path=".")
        with patch.object(self.inkling, "chat", return_value=reply) as chat, \
                patch.dict(self.inkling.TOOLS, {"list_dir": operation}), \
                contextlib.redirect_stdout(io.StringIO()) as output:
            self.inkling.run_task([], "Try the task")
        self.assertEqual(operation.call_count, 3)
        self.assertEqual(chat.call_count, 4)
        self.assertIn("repeated the same list_dir", output.getvalue())

    def test_task_stops_after_forty_model_steps(self):
        operation = Mock(return_value="done")
        replies = [tool_reply("list_dir", path=str(i)) for i in range(40)]
        with patch.object(self.inkling, "chat", side_effect=replies) as chat, \
                patch.dict(self.inkling.TOOLS, {"list_dir": operation}), \
                contextlib.redirect_stdout(io.StringIO()) as output:
            self.inkling.run_task([], "Keep working")
        self.assertEqual(chat.call_count, 40)
        self.assertEqual(operation.call_count, 40)
        self.assertIn("Stopped after 40 steps", output.getvalue())

    def test_computer_abort_stops_task(self):
        self.inkling.computer = True
        operation = Mock(side_effect=self.inkling.Abort("pointer in the top-left corner"))
        with patch.object(self.inkling, "chat", return_value=tool_reply("click", x=10, y=10)) as chat, \
                patch.dict(self.inkling.COMPUTER_TOOLS, {"click": operation}), \
                contextlib.redirect_stdout(io.StringIO()) as output:
            self.inkling.run_task([], "Click the button")
        chat.assert_called_once()
        operation.assert_called_once_with(x=10, y=10)
        self.assertIn("Stopped: pointer in the top-left corner", output.getvalue())


if __name__ == "__main__":
    unittest.main()
