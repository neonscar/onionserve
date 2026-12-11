import base64
import http.client
import os
import socket
import tempfile
import threading
import unittest
from pathlib import Path

from onionserve import auth, config
from onionserve.server import OnionHTTPServer


class UnixConnection(http.client.HTTPConnection):
    def __init__(self, path:str) -> None:
        super().__init__("localhost", timeout=10)
        self.path = path

    def connect(self) -> None:
        self.sock = socket.socket(socket.AF_UNIX)
        self.sock.settimeout(self.timeout)
        self.sock.connect(self.path)


class ServerTest(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        base = Path(temp.name)
        os.environ["XDG_STATE_HOME"] = str(base / "state")
        self.share = base / "share"
        (self.share / "sub").mkdir(parents=True)
        (self.share / "a b#.txt").write_text("hello")
        (self.share / "sub" / "x.txt").write_text("x")
        (self.share / ".hidden").write_text("secret")
        (base / "outside.txt").write_text("secret")
        (self.share / "escape").symlink_to(base / "outside.txt")
        (self.share / "alias").symlink_to(self.share / ".hidden")
        self.settings = config.Config(str(self.share))
        self.socket_path = str(base / "web.sock")
        server = OnionHTTPServer(Path(self.socket_path), self.settings)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)

    def get(
        self, path:str, password:str | None=None
    ) -> tuple[int, bytes, dict[str, str]]:
        headers = {}
        if password is not None:
            token = base64.b64encode(f"u:{password}".encode()).decode()
            headers["Authorization"] = f"Basic {token}"
        connection = UnixConnection(self.socket_path)
        connection.request("GET", path, headers=headers)
        response = connection.getresponse()
        result = response.status, response.read(), dict(response.headers)
        connection.close()
        return result

    def test_listing_and_download(self) -> None:
        status, body, headers = self.get("/")
        self.assertEqual(status, 200)
        self.assertIn(b"a%20b%23.txt", body)
        self.assertNotIn(b"hidden", body)
        self.assertNotIn(b"escape", body)
        self.assertNotIn("Server", headers)
        self.assertEqual(self.get("/a%20b%23.txt")[1], b"hello")
        self.assertEqual(self.get("/sub/x.txt")[1], b"x")
        self.assertEqual(self.get("/sub")[0], 301)

    def test_blocked_paths(self) -> None:
        for path in (
            "/.hidden", "/escape", "/alias", "/../outside.txt",
            "/%2e%2e/outside.txt", "/sub/..%2f..%2foutside.txt", "/%00",
        ):
            self.assertEqual(self.get(path)[0], 404, path)

    def test_password(self) -> None:
        record = auth.hash_password("correct horse")
        self.settings.password = record
        for path in ("/", "/a%20b%23.txt", "/missing"):
            self.assertEqual(self.get(path)[0], 401, path)
        self.assertEqual(self.get("/", "wrong")[0], 401)
        self.assertEqual(self.get("/", "correct horse")[0], 200)
        self.assertEqual(self.get("/sub/x.txt", "correct horse")[1], b"x")

    def test_home_with_keys_is_refused(self) -> None:
        with self.assertRaises(config.ConfigError):
            config.check_directory(config.base_dir().parent)


if __name__ == "__main__":
    unittest.main()
