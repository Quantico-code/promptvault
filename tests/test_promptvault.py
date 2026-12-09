"""Tests for promptvault. Run: python3 -m unittest discover -s tests -v"""

import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import promptvault  # noqa: E402


class TestStore(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = os.path.join(self.tmp.name, "vault.json")

    def test_load_missing_is_empty(self):
        store = promptvault.load(self.path)
        self.assertEqual(store["prompts"], [])

    def test_save_load_roundtrip(self):
        store = promptvault.load(self.path)
        promptvault.add(store, "code-review", "Review this diff", ["code"])
        promptvault.save(self.path, store)
        again = promptvault.load(self.path)
        self.assertEqual(len(again["prompts"]), 1)
        self.assertEqual(again["prompts"][0]["text"], "Review this diff")

    def test_load_bad_json(self):
        with open(self.path, "w", encoding="utf-8") as fh:
            fh.write("{not json")
        with self.assertRaises(promptvault.UsageError):
            promptvault.load(self.path)

    def test_load_wrong_shape(self):
        with open(self.path, "w", encoding="utf-8") as fh:
            json.dump({"prompts": "nope"}, fh)
        with self.assertRaises(promptvault.UsageError):
            promptvault.load(self.path)


class TestPrompts(unittest.TestCase):
    def setUp(self):
        self.store = {"version": 1, "prompts": []}

    def test_add(self):
        prompt = promptvault.add(self.store, "explain", "Explain this code", ["code", "teach"])
        self.assertEqual(prompt["name"], "explain")
        self.assertEqual(prompt["tags"], ["code", "teach"])
        self.assertEqual(prompt["used"], 0)

    def test_add_duplicate_refused(self):
        promptvault.add(self.store, "explain", "One", [])
        with self.assertRaises(promptvault.UsageError):
            promptvault.add(self.store, "explain", "Two", [])

    def test_add_force_replaces(self):
        promptvault.add(self.store, "explain", "One", [])
        promptvault.add(self.store, "explain", "Two", ["new"], force=True)
        self.assertEqual(len(self.store["prompts"]), 1)
        self.assertEqual(self.store["prompts"][0]["text"], "Two")
        self.assertEqual(self.store["prompts"][0]["tags"], ["new"])

    def test_add_name_with_space_refused(self):
        with self.assertRaises(promptvault.UsageError):
            promptvault.add(self.store, "two words", "Text", [])

    def test_add_empty_text_refused(self):
        with self.assertRaises(promptvault.UsageError):
            promptvault.add(self.store, "empty", "   ", [])

    def test_get_increments_used(self):
        promptvault.add(self.store, "explain", "Text", [])
        promptvault.get(self.store, "explain")
        promptvault.get(self.store, "explain")
        self.assertEqual(self.store["prompts"][0]["used"], 2)

    def test_get_missing(self):
        with self.assertRaises(promptvault.UsageError):
            promptvault.get(self.store, "nope")

    def test_remove(self):
        promptvault.add(self.store, "explain", "Text", [])
        promptvault.remove(self.store, "explain")
        self.assertEqual(self.store["prompts"], [])

    def test_remove_missing(self):
        with self.assertRaises(promptvault.UsageError):
            promptvault.remove(self.store, "nope")

    def test_search_text(self):
        promptvault.add(self.store, "explain", "Explain this Python code", ["code"])
        promptvault.add(self.store, "rewrite", "Make this shorter", ["writing"])
        found = promptvault.search(self.store, "python")
        self.assertEqual([p["name"] for p in found], ["explain"])

    def test_search_tags(self):
        promptvault.add(self.store, "explain", "Explain this", ["code"])
        promptvault.add(self.store, "rewrite", "Make this shorter", ["writing"])
        found = promptvault.search(self.store, "writing")
        self.assertEqual([p["name"] for p in found], ["rewrite"])

    def test_clean_tags(self):
        self.assertEqual(promptvault.clean_tags("Code, git  code"), ["code", "git"])


class TestOutput(unittest.TestCase):
    def setUp(self):
        self.prompts = [
            {"name": "explain", "text": "Explain this code in simple words", "tags": ["code"], "used": 3},
            {"name": "rewrite", "text": "Make this shorter", "tags": ["writing"], "used": 1},
        ]

    def test_render_list(self):
        out = promptvault.render_list(self.prompts)
        self.assertIn("NAME", out)
        self.assertIn("explain", out)
        self.assertIn("code", out)

    def test_render_list_empty(self):
        self.assertIn("No prompts yet", promptvault.render_list([]))

    def test_export_md(self):
        out = promptvault.export_md(self.prompts)
        self.assertIn("# Prompt vault", out)
        self.assertIn("## explain", out)
        self.assertIn("Tags: code", out)
        self.assertIn("```text", out)

    def test_copy_without_pbcopy(self):
        with mock.patch.object(promptvault.shutil, "which", return_value=None):
            self.assertFalse(promptvault.copy_to_clipboard("text"))

    def test_copy_with_pbcopy(self):
        with mock.patch.object(promptvault.shutil, "which", return_value="/usr/bin/pbcopy"):
            with mock.patch.object(promptvault.subprocess, "run") as run:
                self.assertTrue(promptvault.copy_to_clipboard("text"))
                run.assert_called_once()


class TestCli(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store = os.path.join(self.tmp.name, "vault.json")

    def run_main(self, argv):
        out = io.StringIO()
        err = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = promptvault.main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_cli_add_and_list(self):
        code, out, _ = self.run_main(
            ["--store", self.store, "add", "explain", "--text", "Explain this", "--tags", "code"])
        self.assertEqual(code, 0)
        self.assertIn("saved explain", out)
        code, out, _ = self.run_main(["--store", self.store, "list"])
        self.assertEqual(code, 0)
        self.assertIn("explain", out)

    def test_cli_add_from_file(self):
        path = os.path.join(self.tmp.name, "prompt.txt")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("From a file")
        code, _, _ = self.run_main(["--store", self.store, "add", "file", "--file", path])
        self.assertEqual(code, 0)
        store = promptvault.load(self.store)
        self.assertEqual(store["prompts"][0]["text"], "From a file")

    def test_cli_duplicate_exits_2(self):
        self.run_main(["--store", self.store, "add", "x", "--text", "One"])
        code, _, err = self.run_main(["--store", self.store, "add", "x", "--text", "Two"])
        self.assertEqual(code, 2)
        self.assertIn("already exists", err)

    def test_cli_get_and_copy(self):
        self.run_main(["--store", self.store, "add", "x", "--text", "Hello"])
        with mock.patch.object(promptvault, "copy_to_clipboard", return_value=True):
            code, out, err = self.run_main(["--store", self.store, "get", "x", "--copy"])
        self.assertEqual(code, 0)
        self.assertIn("Hello", out)
        self.assertIn("copied", err)
        self.assertEqual(promptvault.load(self.store)["prompts"][0]["used"], 1)

    def test_cli_search(self):
        self.run_main(["--store", self.store, "add", "a", "--text", "alpha"])
        self.run_main(["--store", self.store, "add", "b", "--text", "beta"])
        code, out, _ = self.run_main(["--store", self.store, "search", "beta"])
        self.assertEqual(code, 0)
        self.assertIn("b", out)
        self.assertNotIn("alpha", out)

    def test_cli_rm(self):
        self.run_main(["--store", self.store, "add", "x", "--text", "Hello"])
        code, out, _ = self.run_main(["--store", self.store, "rm", "x"])
        self.assertEqual(code, 0)
        self.assertIn("removed x", out)
        self.assertEqual(promptvault.load(self.store)["prompts"], [])

    def test_cli_export(self):
        self.run_main(["--store", self.store, "add", "x", "--text", "Hello"])
        out_path = os.path.join(self.tmp.name, "prompts.md")
        code, _, _ = self.run_main(["--store", self.store, "export", "--md", out_path])
        self.assertEqual(code, 0)
        with open(out_path, encoding="utf-8") as fh:
            self.assertIn("## x", fh.read())

    def test_no_args_dashboard(self):
        self.run_main(["--store", self.store, "add", "x", "--text", "Hello"])
        code, out, _ = self.run_main(["--store", self.store])
        self.assertEqual(code, 0)
        self.assertIn("PromptVault", out)
        self.assertIn("Most used", out)

    def test_no_args_empty_dashboard(self):
        code, out, _ = self.run_main(["--store", self.store])
        self.assertEqual(code, 0)
        self.assertIn("No prompts yet", out)

    def test_help_exits_zero(self):
        with self.assertRaises(SystemExit) as cm:
            promptvault.main(["--help"])
        self.assertEqual(cm.exception.code, 0)


if __name__ == "__main__":
    unittest.main()
