"""python3 -m unittest discover -s tools/build"""
import contextlib, io, os, re, subprocess, sys, tempfile, unittest
from pathlib import Path
from unittest import mock

import art_tests, build, rust_tests, touches, train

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

    def test_keeps_new_functions_that_two_put_in_the_same_place(self):
        start, end = "def a():\n    pass\n\n\n", "def z():\n    pass\n"
        one, two = ("def {}():\n    {}\n\n\n".format(*x) for x in (("one", "x = 1\n    return x"), ("two", "return 2")))
        self.commit({"art/f.py": start + end, "g.py": "a = 1\n"})
        self.branch("one", {"art/f.py": start + one + end, train.VERSION: CODE.format(2)})
        self.branch("two", {"art/f.py": start + two + end, train.VERSION: CODE.format(2)})
        self.branch("again", {"art/f.py": start + one.replace("1", "3") + end})
        self.branch("changed", {"art/f.py": start.replace("pass", "return 5") + end})
        self.branch("other", {"art/f.py": start.replace("pass", "return 6") + end})
        self.assertIsNone(self.merge("one"))
        self.git("sparse-checkout", "set", "crates")  # as train.yml does: most files are not written out
        self.assertIsNone(self.merge("two"))
        self.assertEqual(self.git("show", "HEAD:art/f.py"), start + one + two + end)
        self.assertEqual(train.version_at("HEAD"), 3)
        self.assertEqual(self.merge("again"), ["art/f.py"])  # two ways of doing the same thing
        self.assertIsNone(self.merge("changed"))
        self.assertEqual(self.merge("other"), ["art/f.py"])
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_two_new_files_of_one_name_are_not_put_together(self):
        """Taxis and small wrecks each made a wrecks.rs. Nothing in it had the same name, so it became one file that did not compile."""
        self.branch("one", {"art/new.py": "def one():\n    return 1\n"})
        self.branch("two", {"art/new.py": "def two():\n    return 2\n"})
        self.assertIsNone(self.merge("one"))
        self.assertEqual(self.merge("two"), ["art/new.py"])

    def failing(self, times):
        real, left = train.git, [times]

        def git(*args, check=True):
            if "--no-ff" in args and left[0]:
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

    def test_a_partial_clone_needs_nothing_more_once_it_has_fetched(self):
        """Git 2.56 asks GitHub for what the merge before has just made, gets nothing at all, and the merge fails."""
        many = "".join(f"line {i}\n" for i in range(40))
        self.commit({"both": many, "moved": many.upper(), "alone": "1\n"})
        self.branch("one", {"both": "one\n" + many, train.VERSION: CODE.format(2)})
        self.branch("two", {"both": many + "two\n", "alone": "2\n", "new": "1\n", train.VERSION: CODE.format(2)})
        self.git("checkout", "-q", "two")
        self.git("mv", "moved", "elsewhere")
        self.git("commit", "-qm", "x")
        self.git("checkout", "-q", "main")
        self.git("config", "uploadpack.allowFilter", "true")
        self.git("config", "uploadpack.allowAnySHA1InWant", "true")
        self.git("clone", "-q", "--filter=blob:none", f"file://{os.getcwd()}", "copy")
        os.chdir("copy")
        self.git("config", "user.name", "t")
        self.git("config", "user.email", "t@example.com")
        # Git fetches nothing from a folder by itself unless told that it may.
        with mock.patch.dict(os.environ, GIT_ALLOW_PROTOCOL="file"):
            self.assertIsNone(self.merge("origin/one"))
            train.bring("origin/two")
            with mock.patch.dict(os.environ, GIT_NO_LAZY_FETCH="1"):
                self.assertIsNone(self.merge("origin/two"))
        self.assertEqual(open("both").read(), "one\n" + many + "two\n")
        self.assertEqual(train.version_at("HEAD"), 3)

    def test_a_run_with_old_workflows_starts_a_new_one(self):
        """A label runs the workflows of its pull request. One from before a change called build.py with a part that was gone."""
        rules = dict.fromkeys(train.RULES, "1\n")
        self.commit(rules)
        old = self.git("rev-parse", "HEAD").strip()
        self.commit({"b": "1\n"})
        for sha, other in ((old, False), ("0" * 39 + "1", True)):
            with mock.patch.dict(os.environ, GITHUB_WORKFLOW_SHA=sha):
                self.assertEqual(train.old_rules(), other)
        self.commit({train.RULES[1]: "2\n"})
        with mock.patch.dict(os.environ, GITHUB_WORKFLOW_SHA=old), mock.patch.object(train, "api") as api, mock.patch.object(train, "sweep") as sweep:
            with contextlib.redirect_stdout(io.StringIO()):
                train.join({8, 7})
        sweep.assert_not_called()
        self.assertEqual(api.call_args.args[-1], "inputs[only]=7 8")

    def joined(self, *labels, pushed=0, hours=0, red=(), only=()):
        """Which pull requests a group takes, out of branches pr1, pr2 and so on with these labels. The last was labelled first."""
        given = (train.datetime.now(train.timezone.utc) - train.timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M:%SZ")
        for n in range(1, len(labels) + 1):
            self.git("update-ref", f"refs/pull/{n}/head", f"pr{n}")
        self.git("clone", "-q", ".", "copy")
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir("copy")
        self.git("config", "user.name", "t")
        self.git("config", "user.email", "t@example.com")
        self.asked = []

        def api(path, *args):
            self.asked.append((path, *args))
            n = int(re.search(r"/(\d+)|$", path)[1] or 0)
            if path.startswith("pulls?"):
                return [{"number": i, "title": "x", "draft": False, "head": {"sha": str(i)}, "labels": [{"name": l} for l in ls]} for i, ls in enumerate(labels, 1)]
            if path.startswith("commits/"):  # a label afterwards skips the job
                return {"check_runs": [{"conclusion": c, "started_at": t} for c, t in (("skipped", "3"), ("failure" if n in red else "success", "2"), ("failure", "1"))]}
            if "/events" in path:
                return [{"event": "labeled", "label": {"name": "land"}, "created_at": f"2027-01-01T0{9 - n}:00:00Z"}, {"event": "labeled", "label": {"name": "first"}, "created_at": given}]
            return [{"body": train.CLASHES}] * pushed if "/comments?" in path else []
        with mock.patch.object(train, "old_rules", return_value=False), mock.patch.object(train, "api", api), mock.patch.object(train, "unlabel") as self.unlabel, mock.patch.object(train, "say") as said, contextlib.redirect_stdout(io.StringIO()):
            train.join(only)
        return said.call_args.kwargs["numbers"]

    def three(self):
        self.branch("pr1", {"a": "one\n", train.VERSION: CODE.format(2)})
        self.branch("pr2", {"b": "two\n", train.VERSION: CODE.format(2)})
        self.branch("pr3", {"a": "three\n", train.VERSION: CODE.format(2)})

    def test_whoever_waits_longest_goes_first(self):
        self.three()
        self.assertEqual(self.joined(["land"], ["land"], ["land"]), "3 2")

    def test_one_with_a_red_quick_check_stops_nobody(self):
        """Three groups in two hours stopped on stand-in print in a model that one of them had just made."""
        self.three()
        self.assertEqual(self.joined(["land"], ["land"], ["land"], red=(3,)), "2 1")
        self.assertIn(("issues/3/labels/land", "-X", "DELETE"), self.asked)

    def test_nobody_pushes_out_the_one_that_is_first(self):
        """One pull request was pushed out four times in an evening, each time by work landing beside it."""
        self.three()
        self.assertEqual(self.joined(["land"], ["land"], ["first"]), "2")  # not ready yet, but 1 would clash with it
        self.assertFalse([a for a in self.asked if a[0] == "issues/1/comments"])  # and 1 just waits

    def test_a_named_group_waits_for_nobody(self):
        """Taxis, and with them the mend of a fault that stopped one group in four, stayed out of a group that named them."""
        self.three()
        self.assertEqual(self.joined(["land"], ["land"], ["first"], only=(1, 2)), "2 1")

    def test_first_is_not_for_ever(self):
        self.three()
        self.assertEqual(self.joined(["land"], ["land"], ["first"], hours=3), "2 1")
        self.unlabel.assert_called_with(3, "first")

    def test_who_is_pushed_out_again_and_again_gets_to_be_first(self):
        self.three()
        self.joined(["land"], ["land"], ["land"], pushed=3)
        self.assertIn(("issues/1/labels", "-f", "labels[]=first"), self.asked)

    def test_what_is_merged_by_hand_meanwhile(self):
        """The installer was merged while a group of three was checked, and they had to go round again for it."""
        for by_hand, lands in ((".github/workflows/installer.yml", True), ("crates/tl-update/src/work.rs", True), ("docs/a.md", True), ("crates/tl-sim/src/a.rs", False)):
            with self.subTest(by_hand):
                self.git("checkout", "-q", "-B", "side", "main")
                self.commit({"group": by_hand})
                self.git("update-ref", "refs/remotes/origin/train/1", "HEAD")
                self.git("checkout", "-q", "-B", "other", "main")
                self.commit({by_hand: "1\n"})
                self.git("update-ref", "refs/remotes/origin/main", "HEAD")
                self.assertEqual(train.with_main("train/1"), "HEAD" if lands else "origin/train/1")
        users = [p.parent.name for p in (Path(train.__file__).resolve().parents[2] / "crates").glob("*/Cargo.toml") if "tl-update" in p.read_text("utf-8")]
        self.assertEqual(users, ["tl-update"])  # or it would be part of the game

    def test_sweeps_up_after_cancelled_runs(self):
        for name in ("train/1", "train/2", "other"):
            self.git("branch", name)
        self.git("clone", "-q", ".", "copy")
        os.chdir("copy")
        train.sweep()
        train.sweep()
        os.chdir("..")
        self.assertEqual(self.git("branch", "--format=%(refname:short)").split(), ["main", "other"])


def pull(number, *labels):
    return {"number": number, "labels": [{"name": l} for l in ("land", *labels)]}


class Waking(unittest.TestCase):
    def test_a_label_pushes_no_waiting_group_aside(self):
        """Ten that had to land for a release lost their turn to the label of an eleventh."""
        for states, starts in (((), True), (("completed", "cancelled"), True), (("in_progress", "completed"), True), (("pending", "in_progress"), False), (("queued",), False)):
            with mock.patch.object(train, "api", return_value={"workflow_runs": [{"status": s} for s in states]}), mock.patch.object(train, "again") as again, contextlib.redirect_stdout(io.StringIO()):
                train.wake()
            self.assertEqual(again.called, starts, states)


class Blaming(unittest.TestCase):
    def test_only_those_that_can_affect_a_failed_check(self):
        changed = {"1": ["crates/tl-sim/src/a.rs"], "2": ["art/ships/a.py"], "3": ["client/ui/a.gd", "README.md"]}
        self.assertEqual(train.blame(["check / art"], changed), ["2"])
        self.assertEqual(train.blame(["check / client (windows-latest, still)"], changed), ["1", "3"])
        self.assertEqual(train.blame(["check / rust (ubuntu-latest, rest)", "check / art"], changed), ["1", "2"])
        self.assertEqual(train.blame(["check / budget"], changed), ["1", "2", "3"])
        self.assertEqual(train.blame(["check / art"], {"3": changed["3"], "4": ["docs/a.md"]}), ["3", "4"])  # nobody, so anybody

    def test_the_faulty_one_ends_up_alone(self):
        """Whoever is at fault and in whatever order the turns come, all the others land and only that one comes back."""
        for faulty in range(1, 8):
            for turn in (0, 1):
                waiting, back, rounds = {n: pull(n) for n in range(1, 8)}, [], 0
                while waiting:
                    rounds += 1
                    self.assertLess(rounds, 12)
                    group = [p["number"] for p in train.choose(list(waiting.values()), turn + rounds)]
                    self.assertTrue(group)
                    if faulty not in group:
                        for n in group:
                            del waiting[n]
                    elif len(group) == 1:
                        back.append(waiting.pop(faulty)["number"])
                    else:
                        for n in group:
                            waiting[n] = pull(n, f"suspect {len(group)}")
                self.assertEqual(back, [faulty])

    def test_new_ones_do_not_wait_for_suspects(self):
        waiting = [pull(1, "suspect 2"), pull(2, "suspect 2"), pull(3)]
        self.assertEqual([p["number"] for p in train.choose(waiting, 2)], [3])
        self.assertEqual([p["number"] for p in train.choose(waiting, 3)], [1])


    JOBS = [{"id": 1, "name": "join", "conclusion": "success"}, {"id": 2, "name": "check / art", "conclusion": None},
            {"id": 3, "name": "check / rust (ubuntu-latest, rest)", "conclusion": "failure"},
            {"id": 4, "name": "check / rust (ubuntu-latest, bots)", "conclusion": "cancelled"},
            {"id": 5, "name": "check / stop-rust", "conclusion": None}]

    def test_what_ended_because_another_failed_is_no_fault(self):
        self.assertEqual([j["id"] for j in train.culprits(self.JOBS)], [3])
        late = [{**j, "conclusion": "cancelled"} if j["id"] == 2 else {**j, "conclusion": "success"} for j in self.JOBS]
        self.assertEqual([j["id"] for j in train.culprits(late)], [2])  # it ran out of time

    def test_a_group_ends_at_the_first_failure_and_says_what_failed(self):
        """Three groups in a row waited up to 20 minutes for a fault that one test had shown long before."""
        asked = []
        files = {"7": "crates/a.rs", "8": "crates/b.rs", "9": "art/a.py"}

        def api(path, *args):
            asked.append((path, *args))
            return {"jobs": self.JOBS} if "jobs?" in path else []

        def git(*args, **_):
            n = args[-1].rpartition("/")[2]
            return subprocess.CompletedProcess(args, 0, files.get(n, "") if args[0] == "diff" else "", "")

        # What the failed check says must be what ci.yml hands on.
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, GITHUB_OUTPUT=f"{d}/out"):
            self.assertEqual(touches.tell("tl-jobs pay"), "failed: tl-jobs pay")
            said = Path(d, "out").read_text().removeprefix("failed=").strip()
        with mock.patch.object(train, "api", api), mock.patch.object(train, "git", git), \
                mock.patch.dict(os.environ, GITHUB_RUN_ID="5", FAILED=said), mock.patch("sys.argv", ["train.py", "stop", "train/5", "7", "8", "9"]), contextlib.redirect_stdout(io.StringIO()):
            train.main()
        self.assertIn(("issues/7/labels", "-f", "labels[]=suspect 2"), asked)
        self.assertIn(("issues/8/labels", "-f", "labels[]=suspect 2"), asked)
        self.assertFalse([a for a in asked if a[0].startswith("issues/9/")])
        self.assertIn("\ntl-jobs pay\n", next(a for a in asked if a[0] == "issues/7/comments")[2])
        self.assertEqual([a[0] for a in asked[-2:]], ["actions/workflows/train.yml/dispatches", "actions/runs/5/cancel"])
        ci = (Path(__file__).resolve().parents[2] / ".github/workflows/ci.yml").read_text()
        for what in ("rust_tests.py", "build.py ${{", "art_tests.py"):
            self.assertRegex(ci, rf"- id: tests\n(        if: .*\n)?        run: python tools/build/{re.escape(what)}")


class Areas(unittest.TestCase):
    ROOT = Path(__file__).resolve().parents[2]

    def test_a_run_of_one_long_test_says_nothing_about_another(self):
        """`views` was over budget for a day: it was skipped in every run that the train had started for `crowd`."""
        with mock.patch.object(train, "api", lambda *_: {"workflow_runs": [{"display_title": "long tests: only crowd"}]}):
            self.assertTrue(train.lately("crowd"))
            self.assertFalse(train.lately("views"))
        with mock.patch.object(train, "api", lambda *_: {"workflow_runs": [{"display_title": "long tests"}]}):
            self.assertTrue(train.lately("crowd") and train.lately("views"))
        text = Path(__file__).parents[2].joinpath(".github/workflows/long-tests.yml").read_text(encoding="utf-8")
        for job in train.LONG:
            self.assertIn(f"\n  {job}:\n", text)

    def test_a_check_that_is_stopped_has_not_failed(self):
        """A group's comment blamed the Gannet, whose test had only been cut off because another had failed."""
        with contextlib.redirect_stdout(io.StringIO()):
            for code, kind in ((1, SystemExit), (-15, build.Stopped), (0xC000013A, build.Stopped)):
                with mock.patch.object(build.subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, code, "")):
                    with self.assertRaises(SystemExit) as e:
                        build.checked(["x"], 1)
                self.assertIs(type(e.exception), kind)

    def test_the_parts_of_the_art_tests_leave_nothing_out(self):
        found = {("art/places", ".", str(n)): ["t"] * n for n in range(1, 8)}
        parts = [art_tests.part_of(found, f"{k}/2") for k in (1, 2)]
        self.assertEqual(sorted(s for p in parts for s in p), sorted(found))
        ci = self.ROOT.joinpath(".github/workflows/ci.yml").read_text(encoding="utf-8")
        listed = re.search(r"^  art:.*?part: \[(.*?)\]", ci, re.M | re.S)[1].split(", ")
        self.assertEqual(listed, [f"{k}/{len(listed)}" for k in range(1, len(listed) + 1)])
        self.assertEqual(train.area("check / art (1/2)"), touches.AREAS["art"])

    @unittest.skipIf(os.name == "nt", "needs a shell script")
    def test_a_rust_test_that_hangs_is_stopped_and_named(self):
        with tempfile.TemporaryDirectory() as d:
            program = Path(d, "t")
            program.write_text("#!/bin/sh\necho 'test quick has been running for over 60 seconds'\necho 'test quick ... ok'\n"
                               "echo 'test stuck::here has been running for over 60 seconds'\nexec sleep 30\n")
            program.chmod(0o755)
            with mock.patch.object(rust_tests, "LONGEST", 1):
                name, got, _ = rust_tests.run("tl-server", "online", str(program), Path(d))
        self.assertEqual(name, "tl-server online (stopped after 1 s, still in stuck::here)")
        self.assertTrue(got.returncode and "quick ... ok" in got.stdout)

    def test_an_import_that_stands_still_is_stopped_and_tried_again(self):
        def python(code):
            return [sys.executable, "-uc", "import time\n" + code]

        stuck = python("print('a.jpg')\nwhile True: print('b.jpg'); time.sleep(.1)")
        busy = python("for i in range(25): print(i, 'jpg'); time.sleep(.1)")
        with contextlib.redirect_stdout(io.StringIO()) as said:
            self.assertTrue(build.checked(stuck, 60, forgive=build.GONE, still=1))
            self.assertFalse(build.checked(busy, 60, forgive=build.GONE, still=1))
            with self.assertRaises(SystemExit):
                build.checked(stuck, 60, still=1)
        self.assertIn("a.jpg", said.getvalue())

    def test_the_shares_of_the_still_tests_leave_nothing_out(self):
        todo = [("a",), ("b", "x"), ("c",), ("d",), ("e",)]
        one, two = build.share(todo, "still1"), build.share(todo, "still2")
        self.assertEqual(sorted(one + two), todo)
        self.assertLessEqual(len(one) - len(two), 1)
        self.assertEqual([build.share(todo, part) for part in (None, "still")], [todo, todo])

    def test_the_shares_of_the_rust_tests_leave_nothing_out(self):
        for package, folder in (("tl-bots", "tests"), ("tl-server", "crates/tl-server/tests")):
            shares = [rust_tests.targets(package, f"{k}/2") for k in (1, 2)]
            mine = [[t.removeprefix("--test=") for t in share if t.startswith("--test=")] for share in shares]
            self.assertEqual(sorted(mine[0] + mine[1]), sorted(f.stem for f in (self.ROOT / folder).glob("*.rs")))
            self.assertEqual(shares[0][:2], ["--lib", "--bins"])
            takes = [sum(rust_tests.TAKES[package].get(t, rust_tests.REST) for t in share) for share in mine]
            self.assertLess(abs(takes[0] - takes[1]), 60)
            self.assertLessEqual(set(rust_tests.TAKES[package]), {*mine[0], *mine[1]})
        # Everything that a group shares out is there from the first to the last.
        ci = self.ROOT.joinpath(".github/workflows/ci.yml").read_text(encoding="utf-8")
        for what in ("bots --part {}/2", "server --part {}/2", "live{}"):
            self.assertEqual([f'"{what.format(k)}"' in ci for k in (1, 2, 3)], [True, True, False])

    def test_every_long_job_has_an_area(self):
        jobs = re.findall(r"^  (\w+):\n    needs: changes", (self.ROOT / ".github/workflows/ci.yml").read_text("utf-8"), re.M)
        self.assertGreaterEqual(len(jobs), 3)
        self.assertLessEqual(set(jobs), set(touches.AREAS))

    def test_rust_checks_run_for_everything_that_rust_reads(self):
        found = set()
        for folder in ("crates", "tests"):
            for f in (self.ROOT / folder).rglob("*.rs"):
                found.update(re.findall(r'"(?:/?(?:\.\./)+)?((?:client|data|docs|tools|art)/[\w./-]*)', f.read_text("utf-8")))
        self.assertGreater(len(found), 5)
        self.assertEqual([p for p in sorted(found) if not (p + "/").startswith(touches.AREAS["rust"])], [])


if __name__ == "__main__":
    unittest.main()
