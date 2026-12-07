"""Entry points on an unsupported Python say so in one line instead of a traceback. Run: python -B -m unittest discover tests"""
import contextlib
import io
import json
import runpy
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1].parent


def run_as_main(path, version=(3, 8, 0), maxsize=sys.maxsize):
    """(exit code or message, stdout) of a script run as __main__ under a faked interpreter version / bitness."""
    out = io.StringIO()
    sys.path.insert(0, str(path.parent))
    try:
        with mock.patch.object(sys, 'version_info', version), mock.patch.object(sys, 'maxsize', maxsize), \
                contextlib.redirect_stdout(out), mock.patch.object(sys, 'argv', [str(path)]), \
                mock.patch.object(sys, 'stdin', io.TextIOWrapper(io.BytesIO(b'{}'))):
            runpy.run_path(str(path), run_name='__main__')
    except SystemExit as stop:
        return stop.code, out.getvalue()
    finally:
        sys.path.remove(str(path.parent))
    return None, out.getvalue()


class PythonGuard(unittest.TestCase):
    # FAILS WHEN: the injector entries answer an old or 32-bit Python with a traceback instead of one JSON error line
    def test_injector_entries(self):
        for name in ('own_child.py', 'sdl_input.py'):
            for version, maxsize in (((3, 8, 0), sys.maxsize), ((3, 12, 0), 2 ** 31 - 1)):
                code, out = run_as_main(ROOT / 'input' / name, version, maxsize)
                self.assertEqual(1, code, name)
                lines = out.splitlines()
                self.assertEqual(1, len(lines), name)
                self.assertTrue(json.loads(lines[0])['error'].startswith('python_unsupported: '), name)

    # FAILS WHEN: the MCP server on an old Python dies with a traceback instead of naming the version it needs
    def test_mcp_entry(self):
        code, _ = run_as_main(ROOT / 'mcp_server' / 'nwntf_mcp.py')
        self.assertIsInstance(code, str)
        self.assertIn('Python 3.10', code)


if __name__ == '__main__':
    unittest.main()
