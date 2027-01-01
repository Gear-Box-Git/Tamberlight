"""python3 -m unittest discover -s tools/build"""
import contextlib, io, os, subprocess, tempfile, unittest
from unittest import mock

import train

CODE = "pub const PROTOCOL: u32 = {};\nfn a() {{}}\n"


class Merging(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(folder.name)
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.name", "t")
        self.git("config", "user.email", "t@example.com")
        self.commit({train.VERSION: CODE.format(1), "a": "1\n"})

    def git(self, *args):
        return subprocess.run(["git", *args], check=True, capture_output=True, text=True).stdout

    def commit(self, files):
        for name, text in files.items():
            if os.path.dirname(name):
                os.makedirs(os.path.dirname(name), exist_ok=True)
            with open(name, "w") as f:
                f.write(text)
        self.git("add", "-A")
        self.git("commit", "-qm", "x")

    def branch(self, name, files):
        self.git("checkout", "-q", "-b", name, "main")
        self.commit(files)
        self.git("checkout", "-q", "--detach", "main")

    def merge(self, name):
        with contextlib.redirect_stdout(io.StringIO()) as self.said:
            return train.merge(7, name, name)

    def test_merges_and_counts_versions(self):
        self.branch("one", {train.VERSION: CODE.format(2), "b": "1\n"})
        self.branch("two", {train.VERSION: CODE.format(2), "c": "1\n"})
        self.assertIsNone(self.merge("one"))
        self.assertIsNone(self.merge("two"))
        self.assertEqual(train.version_at("HEAD"), 3)

    def test_says_which_files_clash(self):
        self.branch("one", {"a": "2\n"})
        self.branch("two", {"a": "3\n"})
        self.assertIsNone(self.merge("one"))
        self.assertEqual(self.merge("two"), ["a"])
        self.assertIn("CONFLICT", self.said.getvalue())
        self.assertEqual(self.git("status", "--porcelain"), "")

    def failing(self, times):
        real, left = train.git, [times]

        def git(*args, check=True):
            if args[0] == "merge" and args[1] == "--no-ff" and left[0]:
                left[0] -= 1
                return subprocess.CompletedProcess(args, 128, "", "fatal: could not fetch")
            return real(*args, check=check)
        return mock.patch.object(train, "git", git)

    def test_tries_again_when_git_itself_fails(self):
        self.branch("one", {"b": "1\n"})
        with self.failing(1):
            self.assertIsNone(self.merge("one"))
        self.assertIn("could not fetch", self.said.getvalue())

    def test_git_failing_is_no_clash(self):
        self.branch("one", {"b": "1\n"})
        with self.failing(2), self.assertRaises(train.Broken):
            self.merge("one")


if __name__ == "__main__":
    unittest.main()
