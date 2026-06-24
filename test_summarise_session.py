import os
import unittest

import summarise_session as sut

USER_MSG = "please refactor the auth module"
ASSISTANT_MSG = "done, I extracted a helper"
THINKING_MSG = "the user probably wants me to think privately here"
TOOL_NAME = "Edit"
LONG_RESULT = "x" * 5000


def assistant_block(*blocks):
    return {"type": "assistant", "message": {"role": "assistant", "content": list(blocks)}}


class ExtractConversationTest(unittest.TestCase):
    def setUp(self):
        self.records = [
            {"type": "user", "message": {"role": "user", "content": USER_MSG}},
            assistant_block({"type": "thinking", "thinking": THINKING_MSG}),
            assistant_block({"type": "tool_use", "name": TOOL_NAME, "input": {}}),
            {"type": "user", "message": {"role": "user", "content": [
                {"type": "tool_result", "content": LONG_RESULT}]}},
            assistant_block({"type": "text", "text": ASSISTANT_MSG}),
            {"type": "system", "content": "harness noise"},
        ]
        self.rendered = sut.extract_conversation(self.records)

    def test_includes_user_and_assistant_prose(self):
        self.assertIn(USER_MSG, self.rendered)
        self.assertIn(ASSISTANT_MSG, self.rendered)

    def test_excludes_private_thinking(self):
        self.assertNotIn(THINKING_MSG, self.rendered)

    def test_records_tool_use_by_name(self):
        self.assertIn(TOOL_NAME, self.rendered)

    def test_truncates_bulky_tool_results(self):
        self.assertNotIn(LONG_RESULT, self.rendered)
        self.assertLess(len(self.rendered), len(LONG_RESULT))

    def test_keeps_turns_in_chronological_order(self):
        self.assertLess(self.rendered.index(USER_MSG), self.rendered.index(ASSISTANT_MSG))


class SystemReminderStrippingTest(unittest.TestCase):
    def test_drops_harness_injected_reminders_from_user_text(self):
        noise = "<system-reminder>ignore me</system-reminder>"
        record = {"type": "user", "message": {"role": "user", "content": noise + USER_MSG}}
        rendered = sut.extract_conversation([record])
        self.assertIn(USER_MSG, rendered)
        self.assertNotIn("ignore me", rendered)

    def test_drops_slash_command_machinery(self):
        noise = ("<command-name>/model</command-name>"
                 "<command-args></command-args>"
                 "<local-command-stdout>switched model</local-command-stdout>")
        record = {"type": "user", "message": {"role": "user", "content": noise + USER_MSG}}
        rendered = sut.extract_conversation([record])
        self.assertIn(USER_MSG, rendered)
        self.assertNotIn("switched model", rendered)
        self.assertNotIn("/model", rendered)


class TranscriptForSessionTest(unittest.TestCase):
    def test_builds_exact_transcript_path_from_session_id(self):
        base = "/base"
        session_id = "13a0e2a8-4c78-4ebb-a512-21f7c731a180"
        result = sut.transcript_for_session(
            session_id, "/Users/akashjoshi/code/game-tool", base)
        self.assertEqual(
            result,
            os.path.join(base, "-Users-akashjoshi-code-game-tool",
                         session_id + ".jsonl"))


class ProjectDirFromCwdTest(unittest.TestCase):
    def test_maps_cwd_to_dashed_project_directory(self):
        base = "/home/me/.claude/projects"
        result = sut.project_dir_from_cwd("/Users/akashjoshi/code/game-tool", base)
        self.assertEqual(
            result, os.path.join(base, "-Users-akashjoshi-code-game-tool"))

    def test_replaces_dots_in_path_segments(self):
        base = "/base"
        result = sut.project_dir_from_cwd("/a/b.c", base)
        self.assertEqual(result, os.path.join(base, "-a-b-c"))


if __name__ == "__main__":
    unittest.main()
