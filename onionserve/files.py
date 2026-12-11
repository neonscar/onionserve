import os
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Entry:
    name:str
    is_dir:bool
    size:int


def is_hidden(parts:tuple[str, ...]) -> bool:
    return any(part.startswith(".") for part in parts)


def resolve(root:Path, relative:str) -> Path | None:
    parts = tuple(part for part in relative.split("/") if part)
    if is_hidden(parts) or "\x00" in relative:
        return None
    try:
        base = root.resolve(strict=True)
        target = base.joinpath(*parts).resolve(strict=True)
    except (OSError, RuntimeError):
        return None
    if not target.is_relative_to(base):
        return None
    if is_hidden(target.relative_to(base).parts):
        return None
    if not (target.is_dir() or target.is_file()):
        return None
    return target


def list_directory(root:Path, relative:str) -> list[Entry]:
    folder = resolve(root, relative)
    if folder is None:
        return []
    entries = []
    for name in os.listdir(folder):
        target = resolve(root, f"{relative}/{name}")
        if target is None:
            continue
        try:
            size = target.stat().st_size
        except OSError:
            continue
        entries.append(Entry(name, target.is_dir(), size))
    return sorted(entries, key=lambda e: (not e.is_dir, e.name.lower()))
