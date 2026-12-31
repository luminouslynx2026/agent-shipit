import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))

import importlib.util

def load(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

verify = load("verify")
deps_diff = load("deps_diff")
release = load("release")


class Repo(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.cwd = os.getcwd()
        os.chdir(self.dir)
        self.git("init", "-q")
        self.git("config", "user.email", "t@t")
        self.git("config", "user.name", "t")
        self.git("commit", "--allow-empty", "-m", "chore: init")

    def tearDown(self):
        os.chdir(self.cwd)

    def git(self, *args):
        return subprocess.run(["git", *args], capture_output=True, text=True)

    def write(self, name, content):
        Path(name).write_text(content)


class TestVerify(Repo):
    def test_all_pass(self):
        self.git("checkout", "-q", "-b", "feature")
        self.write("app.py", "x = 1\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "feat: thing")
        rc, out, _ = verify.main.__wrapped__(self.dir) if hasattr(verify.main, "__wrapped__") else (None, None, None)
        # run in-process on this cwd
        import io, contextlib
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            sys.argv = ["verify.py"]
            rc = verify.main()
        self.assertEqual(rc, 0, buf.getvalue())
        self.assertIn("PASS dirty", buf.getvalue())

    def test_dirty_fails(self):
        self.git("checkout", "-q", "-b", "feature")
        self.write("app.py", "x = 1\n")
        import io, contextlib
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            sys.argv = ["verify.py"]
            rc = verify.main()
        self.assertEqual(rc, 1)
        self.assertIn("FAIL dirty", buf.getvalue())

    def test_secret_detected(self):
        self.git("checkout", "-q", "-b", "feature")
        self.write("cfg.py", "KEY = 'AKIAIOSFODNN7EXAMPLE'\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "feat: cfg")
        import io, contextlib
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            sys.argv = ["verify.py"]
            rc = verify.main()
        self.assertIn("FAIL secrets", buf.getvalue())

    def test_debug_artifact(self):
        self.git("checkout", "-q", "-b", "feature")
        self.write("app.py", "def f():\n    breakpoint()\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "feat: oops")
        import io, contextlib
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            sys.argv = ["verify.py"]
            rc = verify.main()
        self.assertIn("FAIL debug", buf.getvalue())

    def test_new_todo(self):
        self.git("checkout", "-q", "-b", "feature")
        self.write("app.py", "# TODO: later\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "feat: note")
        import io, contextlib
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            sys.argv = ["verify.py"]
            rc = verify.main()
        self.assertIn("FAIL todos", buf.getvalue())

    def test_main_branch_guard(self):
        self.write("app.py", "x = 1\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "feat: on main")
        import io, contextlib
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            sys.argv = ["verify.py"]
            rc = verify.main()
        self.assertIn("FAIL branch", buf.getvalue())


class TestRelease(Repo):
    def _commit(self, msg):
        self.write("f.txt", msg)
        self.git("add", "-A")
        self.git("commit", "-q", "-m", msg)

    def test_version_bump_minor(self):
        self.git("tag", "v1.0.0")
        self._commit("feat: new thing")
        import io, contextlib
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            sys.argv = ["release.py"]; rc = release.main()
        self.assertIn('"next": "1.1.0"', buf.getvalue())

    def test_version_bump_major_on_breaking(self):
        self.git("tag", "v1.2.3")
        self._commit("feat!: changed api")
        import io, contextlib
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            sys.argv = ["release.py"]; release.main()
        self.assertIn('"next": "2.0.0"', buf.getvalue())

    def test_patch_bump(self):
        self.git("tag", "v0.1.0")
        self._commit("fix: small bug")
        import io, contextlib
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            sys.argv = ["release.py"]; release.main()
        self.assertIn('"next": "0.1.1"', buf.getvalue())


if __name__ == "__main__":
    unittest.main()
