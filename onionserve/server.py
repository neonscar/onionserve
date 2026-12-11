import os
import shutil
import socketserver
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit

from onionserve import files, page
from onionserve.auth import Authenticator
from onionserve.config import Config


MAX_CONNECTIONS = 64


class Handler(BaseHTTPRequestHandler):
    server:"OnionHTTPServer"
    timeout = 300

    def do_GET(self) -> None:
        self.handle_request()

    def do_HEAD(self) -> None:
        self.handle_request()

    def handle_request(self) -> None:
        settings = self.server.settings
        root = Path(settings.directory)
        if settings.password and not self.server.authenticator.check(
            self.headers.get("Authorization", ""), settings.password
        ):
            self.send_login()
            return
        url_path = urlsplit(self.path).path
        relative = unquote(url_path, errors="surrogateescape").strip("/")
        target = files.resolve(root, relative)
        if target is None:
            self.send_error(HTTPStatus.NOT_FOUND)
        elif target.is_file():
            self.send_file(target, Path(relative).name)
        elif not url_path.endswith("/"):
            self.send_redirect(f"{url_path.rstrip('/')}/")
        else:
            self.send_listing(root, relative)

    def send_response(self, code:int, message:str | None=None) -> None:
        # Skips the Server and Date headers of the base class
        self.send_response_only(code, message)

    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; style-src 'unsafe-inline'",
        )
        super().end_headers()

    def send_login(self) -> None:
        self.send_response(HTTPStatus.UNAUTHORIZED)
        self.send_header(
            "WWW-Authenticate", 'Basic realm="Password", charset="UTF-8"'
        )
        self.send_header("Content-Length", "0")
        self.end_headers()

    def send_redirect(self, location:str) -> None:
        self.send_response(HTTPStatus.MOVED_PERMANENTLY)
        self.send_header("Location", f"/{location.lstrip('/')}")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def send_listing(self, root:Path, relative:str) -> None:
        body = page.render(relative, files.list_directory(root, relative))
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def send_file(self, path:Path, name:str) -> None:
        try:
            handle = path.open("rb")
        except OSError:
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        with handle:
            size = os.fstat(handle.fileno()).st_size
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Length", str(size))
            self.send_header(
                "Content-Disposition",
                f"attachment; filename*=UTF-8''{quote(os.fsencode(name))}",
            )
            self.end_headers()
            if self.command == "HEAD":
                return
            try:
                shutil.copyfileobj(handle, self.wfile)
            except (BrokenPipeError, ConnectionResetError, TimeoutError):
                self.close_connection = True

    def log_message(self, format:str, *args:object) -> None:
        pass


class OnionHTTPServer(
    socketserver.ThreadingMixIn, socketserver.UnixStreamServer
):
    daemon_threads = True

    def __init__(self, socket_path:Path, settings:Config) -> None:
        self.settings = settings
        self.authenticator = Authenticator()
        self._slots = threading.BoundedSemaphore(MAX_CONNECTIONS)
        socket_path.unlink(missing_ok=True)
        super().__init__(str(socket_path), Handler)
        socket_path.chmod(0o600)

    def process_request(self, request:object, client_address:object) -> None:
        if not self._slots.acquire(blocking=False):
            self.shutdown_request(request)
            return
        super().process_request(request, client_address)

    def process_request_thread(
        self, request:object, client_address:object
    ) -> None:
        try:
            super().process_request_thread(request, client_address)
        finally:
            self._slots.release()
