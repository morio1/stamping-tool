"""Preserve the source's directory hierarchy, including empty PDF folders."""
import json
from pathlib import Path


def input_directories(source, output=None):
    source = Path(source).resolve()
    output = Path(output).resolve() if output else None
    return sorted({p.relative_to(source).as_posix() for p in source.rglob("*")
                   if p.is_dir() and not p.is_symlink() and p.resolve().is_relative_to(source)
                   and not (output and p.resolve().is_relative_to(output))})


def mirror_directories(source, output):
    output = Path(output).resolve()
    directories = input_directories(source, output)
    for relative in directories:
        target = output / relative
        if not target.resolve().is_relative_to(output):
            raise ValueError("Output directory mapping escapes the selected folder")
        target.mkdir(parents=True, exist_ok=True)
    return directories


def map_path(audit):
    audit = Path(audit)
    return audit.with_name(audit.stem + "-folders.json")


def write_map(audit, directories, count):
    path = map_path(audit)
    path.write_text(json.dumps({"directories": directories, "input_pdf_count": count,
                                "policy": "Preserve source folders and PDF names; non-PDF files are not copied."}, indent=2), encoding="utf-8")
    return path
