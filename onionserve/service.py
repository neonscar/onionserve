import contextlib
import fcntl
import os
import shutil
import signal
import subprocess
import sys
import threading
import time
from collections.abc import Iterator
from pathlib import Path

from onionserve import config, tor
from onionserve.server import OnionHTTPServer


START_TIMEOUT_SECONDS = 180
STOP_TIMEOUT_SECONDS = 15


@contextlib.contextmanager
def command_lock() -> Iterator[None]:
    config.make_private_dir(config.base_dir())
    with (config.base_dir() / "command.lock").open("w") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        yield


def is_running() -> bool:
    with (config.base_dir() / "daemon.lock").open("a") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return True
    return False


def remove_share() -> None:
    shutil.rmtree(config.share_dir(), ignore_errors=True)


def start(settings:config.Config) -> str:
    with command_lock():
        if is_running():
            raise config.ConfigError("Already running, use: onionserve stop")
        tor.find_tor()
        remove_share()
        config.save(settings)
        return wait_until_ready(spawn_daemon())


def spawn_daemon() -> subprocess.Popen:
    main_file = Path(__file__).resolve().parent.parent / "main.py"
    with config.log_file().open("w") as log:
        return subprocess.Popen(
            [sys.executable, "-u", str(main_file), "daemon"],
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=log,
            start_new_session=True,
        )


def wait_until_ready(daemon:subprocess.Popen) -> str:
    deadline = time.monotonic() + START_TIMEOUT_SECONDS
    ready = False
    try:
        while daemon.poll() is None and time.monotonic() < deadline:
            log = config.log_file().read_text(errors="replace")
            address = tor.read_address()
            if address and "Bootstrapped 100%" in log:
                ready = True
                return address
            time.sleep(0.5)
    finally:
        if not ready:
            daemon.terminate()
            daemon.wait()
            remove_share()
    raise config.ConfigError(f"Tor did not start, see {config.log_file()}")


def stop() -> bool:
    with command_lock():
        running = is_running()
        if running:
            pid = int((config.share_dir() / "pid").read_text())
            os.kill(pid, signal.SIGTERM)
            wait_until_stopped(pid)
        remove_share()
        return running


def wait_until_stopped(pid:int) -> None:
    deadline = time.monotonic() + STOP_TIMEOUT_SECONDS
    while is_running():
        if time.monotonic() > deadline:
            os.kill(pid, signal.SIGKILL)
            deadline += STOP_TIMEOUT_SECONDS
        time.sleep(0.1)


def status() -> tuple[config.Config, str | None] | None:
    with command_lock():
        if not is_running():
            return None
        return config.load(), tor.read_address()


def run_daemon() -> int:
    with (config.base_dir() / "daemon.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        (config.share_dir() / "pid").write_text(str(os.getpid()))
        try:
            return serve()
        finally:
            remove_share()


def serve() -> int:
    socket_path = config.share_dir() / "web.sock"
    torrc = tor.write_torrc(socket_path)
    stopping = threading.Event()
    with OnionHTTPServer(socket_path, config.load()) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        process = tor.start_tor(torrc)

        def stop_tor(signum:int, frame:object) -> None:
            stopping.set()
            process.terminate()

        signal.signal(signal.SIGTERM, stop_tor)
        signal.signal(signal.SIGINT, stop_tor)
        code = process.wait()
        server.shutdown()
    return 0 if stopping.is_set() else code or 1
