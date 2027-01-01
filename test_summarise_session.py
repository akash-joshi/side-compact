import json
import os
import tempfile
import unittest
from unittest import mock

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


class ParseJsonlLinenoTest(unittest.TestCase):
    def test_attaches_source_line_numbers_to_records(self):
        text = '{"type": "user"}\n{"type": "assistant"}\n{"type": "system"}\n'
        records = sut.parse_jsonl(text)
        self.assertEqual([record["_lineno"] for record in records], [1, 2, 3])

    def test_preserves_line_numbers_when_blank_or_malformed_lines_skipped(self):
        text = '{"type": "user"}\n\nnot json\n{"type": "assistant"}\n'
        records = sut.parse_jsonl(text)
        self.assertEqual([record["_lineno"] for record in records], [1, 4])


class ExtractConversationAnnotationTest(unittest.TestCase):
    def test_prefixes_turns_with_line_markers_when_lineno_present(self):
        user_record = {"type": "user",
                       "message": {"role": "user", "content": USER_MSG},
                       "_lineno": 7}
        assistant_record = assistant_block(
            {"type": "text", "text": ASSISTANT_MSG})
        assistant_record["_lineno"] = 12
        rendered = sut.extract_conversation([user_record, assistant_record])
        self.assertIn("[L7]", rendered)
        self.assertIn("[L12]", rendered)

    def test_omits_line_markers_when_lineno_absent(self):
        record = {"type": "user",
                  "message": {"role": "user", "content": USER_MSG}}
        rendered = sut.extract_conversation([record])
        self.assertNotIn("[L", rendered)


class BuildSummaryFileTest(unittest.TestCase):
    def test_prepends_header_with_transcript_path_above_body(self):
        transcript_path = "/some/where/session.jsonl"
        body = "## Chapters\n\n### Foo (lines 1-4)\n\nprose"
        result = sut.build_summary_file(body, transcript_path)
        self.assertIn(transcript_path, result)
        self.assertIn(body, result)
        self.assertLess(result.index(transcript_path), result.index(body))


class SummariseEffortTest(unittest.TestCase):
    def _argv_for(self, **kwargs):
        completed = mock.Mock(returncode=0, stdout="summary", stderr="")
        with mock.patch.object(sut.subprocess, "run", return_value=completed) as run:
            sut.summarise("transcript", "sonnet", "brief", **kwargs)
        return run.call_args.args[0]

    def test_summarises_at_the_requested_reasoning_effort(self):
        effort = "high"
        argv = self._argv_for(effort=effort)
        self.assertIn("--effort", argv)
        self.assertEqual(argv[argv.index("--effort") + 1], effort)

    def test_defaults_to_the_cheapest_reasoning_effort(self):
        argv = self._argv_for()
        self.assertEqual(argv[argv.index("--effort") + 1], sut.DEFAULT_EFFORT)
        self.assertEqual(sut.DEFAULT_EFFORT, "low")


class TranscriptForSessionTest(unittest.TestCase):
    def test_builds_exact_transcript_path_from_session_id(self):
        base = "/base"
        session_id = "13a0e2a8-4c78-4ebb-a512-21f7c731a180"
        result = sut.transcript_for_session(
            session_id, "/Users/example/code/sample-project", base)
        self.assertEqual(
            result,
            os.path.join(base, "-Users-example-code-sample-project",
                         session_id + ".jsonl"))


class ProjectDirFromCwdTest(unittest.TestCase):
    def test_maps_cwd_to_dashed_project_directory(self):
        base = "/home/me/.claude/projects"
        result = sut.project_dir_from_cwd("/Users/example/code/sample-project", base)
        self.assertEqual(
            result, os.path.join(base, "-Users-example-code-sample-project"))

    def test_replaces_dots_in_path_segments(self):
        base = "/base"
        result = sut.project_dir_from_cwd("/a/b.c", base)
        self.assertEqual(result, os.path.join(base, "-a-b-c"))


class TranscriptSelectionTest(unittest.TestCase):
    def test_missing_identity_does_not_summarise_latest_transcript(self):
        with tempfile.TemporaryDirectory() as tmp:
            cwd = "/example/project"
            project_dir = sut.project_dir_from_cwd(cwd, tmp)
            os.makedirs(project_dir)
            with open(os.path.join(project_dir, "other-session.jsonl"), "w") as handle:
                handle.write(json.dumps(
                    {"type": "user", "message": {"content": "unrelated session"}}))
            with mock.patch.dict(os.environ, {"CLAUDE_CODE_SESSION_ID": ""}):
                with mock.patch.object(sut, "summarise") as summarise:
                    with self.assertRaisesRegex(SystemExit, "--transcript.*--session-id"):
                        sut.main(["--cwd", cwd, "--projects-base", tmp,
                                  "--out-dir", tmp])
                    summarise.assert_not_called()

    def test_session_id_selects_exact_transcript(self):
        with tempfile.TemporaryDirectory() as tmp:
            cwd = "/example/project"
            transcript = sut.transcript_for_session("target", cwd, tmp)
            os.makedirs(os.path.dirname(transcript))
            with open(transcript, "w") as handle:
                handle.write(json.dumps(
                    {"type": "user", "message": {"content": "target session"}}))
            with mock.patch.object(sut, "summarise", return_value="summary") as summarise:
                sut.main(["--cwd", cwd, "--projects-base", tmp,
                          "--session-id", "target", "--out-dir", tmp])
            self.assertIn("target session", summarise.call_args.args[0])
            with mock.patch.dict(os.environ, {"CLAUDE_CODE_SESSION_ID": "target"}):
                with mock.patch.object(sut, "summarise", return_value="summary") as summarise:
                    sut.main(["--cwd", cwd, "--projects-base", tmp, "--out-dir", tmp])
                self.assertIn("target session", summarise.call_args.args[0])

    def test_explicit_transcript_overrides_session_id(self):
        with tempfile.TemporaryDirectory() as tmp:
            transcript = os.path.join(tmp, "chosen.jsonl")
            with open(transcript, "w") as handle:
                handle.write(json.dumps(
                    {"type": "user", "message": {"content": "chosen session"}}))
            with mock.patch.object(sut, "summarise", return_value="summary") as summarise:
                sut.main(["--transcript", transcript, "--session-id", "missing",
                          "--out-dir", tmp])
            self.assertIn("chosen session", summarise.call_args.args[0])

    def test_missing_session_transcript_does_not_fall_back(self):
        with tempfile.TemporaryDirectory() as tmp:
            cwd = "/example/project"
            project_dir = sut.project_dir_from_cwd(cwd, tmp)
            os.makedirs(project_dir)
            with open(os.path.join(project_dir, "other-session.jsonl"), "w") as handle:
                handle.write(json.dumps(
                    {"type": "user", "message": {"content": "unrelated session"}}))
            with mock.patch.object(sut, "summarise") as summarise:
                with self.assertRaisesRegex(SystemExit, "No transcript found"):
                    sut.main(["--cwd", cwd, "--projects-base", tmp,
                              "--session-id", "missing"])
                summarise.assert_not_called()


class OutputDirTest(unittest.TestCase):
    def test_creates_missing_output_directory(self):
        stamp = "20260101-000000"
        with tempfile.TemporaryDirectory() as tmp:
            transcript = os.path.join(tmp, "sess.jsonl")
            with open(transcript, "w") as handle:
                handle.write(json.dumps(
                    {"type": "user",
                     "message": {"role": "user", "content": USER_MSG}}) + "\n")
                handle.write(json.dumps(
                    assistant_block({"type": "text", "text": ASSISTANT_MSG})) + "\n")
            missing_dir = os.path.join(tmp, "nested", "summaries")
            self.assertFalse(os.path.exists(missing_dir))

            with mock.patch.object(sut, "summarise", return_value="a summary"):
                sut.main(["--transcript", transcript,
                          "--out-dir", missing_dir, "--stamp", stamp])

            written = os.listdir(missing_dir)
            self.assertEqual(
                written, ["session-summary-sess-%s.md" % stamp])


if __name__ == "__main__":
    unittest.main()
