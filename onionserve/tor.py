import os
import shutil
import subprocess
from pathlib import Path

from onionserve.config import (
    ConfigError,
    base_dir,
    make_private_dir,
    share_dir,
)


def find_tor() -> str:
    search = f"{os.environ.get('PATH', '')}:/usr/sbin:/usr/local/sbin"
    binary = shutil.which("tor", path=search)
    if binary is None:
        raise ConfigError("tor is not installed (sudo apt install tor)")
    return binary


def write_torrc(socket_path:Path) -> Path:
    # The data directory stays, so Tor keeps its entry guards between shares
    data = base_dir() / "tor-data"
    service = share_dir() / "service"
    make_private_dir(data)
    make_private_dir(service)
    torrc = share_dir() / "torrc"
    torrc.write_text(
        "SocksPort 0\n"
        f"DataDirectory {data}\n"
        f"HiddenServiceDir {service}\n"
        f"HiddenServicePort 80 unix:{socket_path}\n"
        "Log notice stdout\n",
        encoding="utf-8",
    )
    return torrc


def start_tor(torrc:Path) -> subprocess.Popen:
    return subprocess.Popen([
        find_tor(),
        "--defaults-torrc", os.devnull,
        "-f", str(torrc),
        "__OwningControllerProcess", str(os.getpid()),
    ])


def read_address() -> str | None:
    try:
        hostname = share_dir() / "service" / "hostname"
        return f"http://{hostname.read_text(encoding='ascii').strip()}"
    except FileNotFoundError:
        return None
