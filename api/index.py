"""Vercel Python serverless entrypoint wrapping Blindspot HTTP Handler."""
from pathlib import Path
import sys
from urllib.parse import parse_qsl, urlencode, urlparse

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from blindspot.server import Handler


class handler(Handler):
    def _restore_path(self):
        parsed = urlparse(self.path)
        params = parse_qsl(parsed.query, keep_blank_values=True)
        orig_path = None
        rest = []
        for k, v in params:
            if k == "__path" and orig_path is None:
                orig_path = v if v.startswith("/") else "/" + v
            else:
                rest.append((k, v))
        if orig_path is not None:
            qs = urlencode(rest)
            self.path = f"{orig_path}?{qs}" if qs else orig_path

    def do_GET(self):
        self._restore_path()
        return super().do_GET()

    def do_POST(self):
        self._restore_path()
        return super().do_POST()
