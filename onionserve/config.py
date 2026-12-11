import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path


class ConfigError(Exception):
    pass


@dataclass
class Config:
    directory:str
    password:dict[str, str] | None = None


def base_dir() -> Path:
    root = os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state"
    return Path(root).resolve() / "onionserve"


def share_dir() -> Path:
    return base_dir() / "share"


def log_file() -> Path:
    return base_dir() / "onionserve.log"


def check_directory(directory:Path) -> Path:
    resolved = directory.expanduser().resolve()
    if not resolved.is_dir():
        raise ConfigError(f"Not a directory: {resolved}")
    base = base_dir()
    if base.is_relative_to(resolved) or resolved.is_relative_to(base):
        raise ConfigError(
            f"{resolved} would expose the keys in {base}, choose another one"
        )
    return resolved


def make_private_dir(path:Path) -> None:
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    path.chmod(0o700)


def load() -> Config:
    path = share_dir() / "config.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return Config(data["directory"], data["password"])
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise ConfigError(f"Cannot read {path}") from error


def save(settings:Config) -> None:
    make_private_dir(share_dir())
    path = share_dir() / "config.json"
    path.write_text(json.dumps(asdict(settings), indent=4), encoding="utf-8")
    path.chmod(0o600)
