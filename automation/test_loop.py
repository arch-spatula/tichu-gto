import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from loop import run


class LoopTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.state = Path(tmp.name)
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(self.state)
        env = dict(GIT_AUTHOR_NAME="test", GIT_AUTHOR_EMAIL="test@example.org",
                   GIT_COMMITTER_NAME="test", GIT_COMMITTER_EMAIL="test@example.org")
        settings = patch.dict(os.environ, env, clear=False)
        settings.start()
        self.addCleanup(settings.stop)
        subprocess.run(["git", "init", "-q", "-b", "research/loop", "work"], check=True)
        os.chdir("work")
        subprocess.run(["git", "commit", "-q", "--allow-empty", "-m", "start"], check=True)
        self.fake = self.state / "codex"
        os.environ["PATH"] = str(self.state) + os.pathsep + os.environ["PATH"]

    def launch(self, body):
        self.fake.write_text("#!/bin/sh\nset -eu\n" + body)
        self.fake.chmod(0o700)
        with patch("loop.time.sleep", side_effect=[None]):
            return run(self.state)

    def test_next_study_and_exhaustion(self):
        result = self.launch("""
if test -f docs/research-topics.md; then
    echo EXHAUSTED > ../last.txt
else
    mkdir -p docs experiments/play/010
    touch docs/research-topics.md experiments/play/010/notes.md
    git add docs experiments
    git commit -qm study
    echo COMMITTED > ../last.txt
fi
""")
        self.assertEqual(result, "EXHAUSTED")

    def test_false_progress(self):
        self.assertTrue(self.launch("echo COMMITTED > ../last.txt").startswith("BLOCKED"))

    def test_missing_notes(self):
        result = self.launch("git commit -q --allow-empty -m empty; echo COMMITTED > ../last.txt")
        self.assertIn("누락", result)

    def test_hold_without_experiment(self):
        result = self.launch("""
if test -f docs/research-topics.md; then
    echo EXHAUSTED > ../last.txt
else
    mkdir -p docs/holds
    touch docs/research-topics.md docs/holds/E09.md
    git add docs
    git commit -qm hold
    echo COMMITTED > ../last.txt
fi
""")
        self.assertEqual(result, "EXHAUSTED")

    def test_unfinished_work(self):
        result = self.launch("touch partial; echo EXHAUSTED > ../last.txt")
        self.assertTrue(result.startswith("BLOCKED"))
        self.assertTrue(Path("partial").exists())

    def test_cli_failure(self):
        self.assertIn("코드 7", self.launch("exit 7"))
