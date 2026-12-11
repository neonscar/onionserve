import html
import os
from urllib.parse import quote

from onionserve.files import Entry


STYLE = """
body { font-family: sans-serif; max-width: 50rem; margin: 2rem auto;
       padding: 0 1rem; }
table { width: 100%; border-collapse: collapse; }
td { padding: .4rem; border-bottom: 1px solid #ccc; }
td:last-child { text-align: right; white-space: nowrap; }
"""


def format_size(size:int) -> str:
    value = float(size)
    for unit in ("B", "kB", "MB", "GB"):
        if value < 1000:
            return f"{value:.0f} {unit}" if unit == "B" else (
                f"{value:.1f} {unit}"
            )
        value /= 1000
    return f"{value:.1f} TB"


def display_name(name:str) -> str:
    return html.escape(name.encode("utf-8", "replace").decode("utf-8"))


def make_link(name:str, is_dir:bool) -> str:
    return f"./{quote(os.fsencode(name))}{'/' if is_dir else ''}"


def make_row(entry:Entry) -> str:
    suffix = "/" if entry.is_dir else ""
    size = "" if entry.is_dir else format_size(entry.size)
    return (
        f'<tr><td><a href="{make_link(entry.name, entry.is_dir)}">'
        f"{display_name(entry.name)}{suffix}</a></td><td>{size}</td></tr>"
    )


def render(relative:str, entries:list[Entry]) -> bytes:
    title = display_name(f"/{relative}")
    rows = "".join(make_row(entry) for entry in entries)
    if relative:
        rows = f'<tr><td><a href="../">..</a></td><td></td></tr>{rows}'
    if not rows:
        rows = "<tr><td>No files</td><td></td></tr>"
    return (
        '<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width">'
        f"<title>{title}</title><style>{STYLE}</style></head><body>"
        f"<h1>{title}</h1><table>{rows}</table></body></html>"
    ).encode("utf-8")
