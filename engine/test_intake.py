import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from intake import application, LIMIT


class IntakeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.spool = Path(tmp.name) / "private"
        with patch("intake.check", return_value={(2, 4): 1.0}):
            self.app = application(Path(tmp.name) / "checkout", self.spool)
        self.data = dict(file="2x4_Abcde.txt", claim="ordinary", github="", paper="",
                         coordinates="\n".join(map(str, [1,0,0,1,.6,.8,-.8,.6]+[0]*8)))

    def post(self, action, length=None):
        raw = json.dumps(self.data).encode()
        env = {"PATH_INFO": action, "REQUEST_METHOD": "POST", "CONTENT_TYPE": "application/json",
               "CONTENT_LENGTH": str(length or len(raw)), "wsgi.input": io.BytesIO(raw)}
        return json.loads(self.app(env, lambda *args: None)[0])

    def test_submit_after_check(self):
        self.assertEqual(self.post("/check")["rows"][0]["status"], "submitted")
        self.assertFalse(list(self.spool.iterdir()))
        self.data.update(claim="conjectural", paper="https://arxiv.org/abs/1907.07848")
        result = self.post("/submit")
        self.assertEqual(json.loads((self.spool/(result["ticket"]+".json")).read_text()), self.data)

    def test_direct_submissions_are_rechecked(self):
        for change in (dict(file="../2x4_ABC.txt"), dict(file="2x90000_ABC.txt"),
                       dict(claim="proven"), dict(coordinates="1\n0\n"*4+"0\n"*8)):
            with patch.dict(self.data, change):
                self.assertIn("error", self.post("/submit"))
        self.assertIn("error", self.post("/submit", LIMIT+1))
        self.assertFalse(list(self.spool.iterdir()))


if __name__ == "__main__":
    unittest.main()
