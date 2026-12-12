"""Database path resolution, missing-database handling, read-only access and startup failure handling."""
import io
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from pipeline import api, db

ROOT = Path(__file__).resolve().parents[2]


def make_db(path: Path, schema=True) -> None:
    con = sqlite3.connect(str(path))
    if schema:
        con.executescript(db.SCHEMA)
    else:
        con.execute('CREATE TABLE unrelated (x)')
    con.commit()
    con.close()


class DbPathTests(unittest.TestCase):
    def setUp(self):
        # Spaces, Arabic and URI-special characters, as in the real project folder.
        self.tmp = Path(tempfile.mkdtemp(prefix='law db مسابقه # 50% ?'.replace('?', '')))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

    def test_default_path_is_absolute_and_under_project(self):
        self.assertTrue(db.ROOT.is_absolute())
        self.assertEqual(db.ROOT, ROOT)
        if not os.environ.get('LAWSIMPLY_DB'):
            self.assertEqual(db.DB_PATH, ROOT / 'data' / 'lawsimply.db')

    def test_missing_database_raises_and_creates_nothing(self):
        missing = self.tmp / 'sub' / 'lawsimply.db'
        with self.assertRaises(db.DatabaseMissing) as ctx:
            db.connect_ro(missing)
        self.assertIn(str(missing), str(ctx.exception))
        self.assertIn('LAWSIMPLY_DB', str(ctx.exception))
        self.assertFalse(missing.exists())
        self.assertFalse(missing.parent.exists())

    def test_read_only_connection_with_arabic_spaces_and_special_chars(self):
        path = self.tmp / 'قاعدة بيانات #1.db'
        make_db(path)
        con = db.connect_ro(path)
        try:
            self.assertEqual(con.execute('SELECT COUNT(*) FROM articles').fetchone()[0], 0)
            with self.assertRaises(sqlite3.OperationalError) as ctx:
                con.execute("INSERT INTO events(at, level, stage, message) VALUES ('t','i','s','m')")
            self.assertIn('readonly', str(ctx.exception).replace('-', ''))
        finally:
            con.close()
        self.assertEqual(sorted(p.name for p in self.tmp.iterdir()), ['قاعدة بيانات #1.db'])  # no journal files left

    def test_relative_path_is_independent_of_later_cwd(self):
        path = self.tmp / 'lawsimply.db'
        make_db(path)
        cwd = os.getcwd()
        try:
            os.chdir(self.tmp)
            con = db.connect_ro('lawsimply.db')
            con.close()
        finally:
            os.chdir(cwd)

    def test_check_database_rejects_foreign_database(self):
        path = self.tmp / 'other.db'
        make_db(path, schema=False)
        with redirect_stdout(io.StringIO()), self.assertRaises(RuntimeError):
            api.check_database(path)

    def test_check_database_accepts_valid_schema(self):
        path = self.tmp / 'ok.db'
        make_db(path)
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(api.check_database(path), 0)
        self.assertIn(str(path), out.getvalue())

    def env(self, **extra):
        # No PYTHONIOENCODING/PYTHONUTF8: reproduce a plain Windows pipe (cp1252) with an Arabic path.
        env = {k: v for k, v in os.environ.items() if k not in ('PYTHONIOENCODING', 'PYTHONUTF8', 'LAW_DB_PATH')}
        return {**env, **extra}

    def test_env_override_resolves_absolute(self):
        path = self.tmp / 'override.db'
        out = subprocess.run([sys.executable, '-c', 'from pipeline import db; print(db.DB_PATH)'], cwd=ROOT,
                             env=self.env(LAWSIMPLY_DB=str(path), PYTHONIOENCODING='utf-8'), capture_output=True, text=True, encoding='utf-8', timeout=60)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(Path(out.stdout.strip()), path.resolve())

    def test_api_exits_cleanly_when_database_missing(self):
        missing = self.tmp / 'missing.db'
        out = subprocess.run([sys.executable, '-m', 'pipeline.api', '--port', '0'], cwd=ROOT,
                             env=self.env(LAWSIMPLY_DB=str(missing)), capture_output=True, text=True, encoding='utf-8', timeout=60)
        self.assertEqual(out.returncode, 2)
        self.assertIn('Legislation database not found', out.stderr)
        self.assertNotIn('Traceback', out.stderr)
        self.assertFalse(missing.exists())

    @unittest.skipUnless(shutil.which('node') and (ROOT / 'node_modules' / 'vite').is_dir(), 'node/vite not installed')
    def test_dev_all_stops_when_api_fails(self):
        out = subprocess.run(['node', str(ROOT / 'scripts' / 'dev-all.mjs')], cwd=self.tmp,  # unrelated cwd on purpose
                             env=self.env(LAWSIMPLY_DB=str(self.tmp / 'missing.db'), PYTHON=sys.executable),
                             capture_output=True, text=True, encoding='utf-8', timeout=120)
        self.assertEqual(out.returncode, 2, out.stdout + out.stderr)
        self.assertIn('database is missing', out.stderr)


@unittest.skipUnless(db.DB_PATH.is_file(), 'no local legislation database')
class RealDatabaseTests(unittest.TestCase):
    def test_real_database_opens_read_only_and_passes_check(self):
        before = db.DB_PATH.stat().st_mtime_ns
        with redirect_stdout(io.StringIO()):
            self.assertGreater(api.check_database(), 0)
        self.assertEqual(db.DB_PATH.stat().st_mtime_ns, before)


if __name__ == '__main__':
    unittest.main()
