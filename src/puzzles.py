"""Puzzle loader for prompt fixtures.

A puzzle is identified by its id, which never changes; its name can. The id is both PUZZLE_ID and the filename's
prefix (puzzles/001_panopticon.py), so a duplicate can be found without running the other files.
"""

from __future__ import annotations

from dataclasses import dataclass
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path
import re
from types import ModuleType
from typing import Iterable


@dataclass(frozen=True)
class Puzzle:
    id: int
    name: str
    title: str | None
    version: str | None
    text: str
    metadata: dict
    path: Path


def _default_puzzle_dir() -> Path:
    return Path(__file__).resolve().parents[1] / "puzzles"


def _load_module(path: Path) -> ModuleType:
    loader = SourceFileLoader(path.stem, str(path))
    spec = spec_from_loader(path.stem, loader)
    if spec is None:
        raise ImportError(f"Unable to load puzzle module: {path}")
    module = module_from_spec(spec)
    if spec.loader is None:
        raise ImportError(f"Unable to load puzzle module: {path}")
    spec.loader.exec_module(module)
    return module


def _coerce_metadata(value: object) -> dict:
    if value is None:
        return {}
    if isinstance(value, dict):
        return value
    raise TypeError("PUZZLE_METADATA must be a dict if provided")


def _build_puzzle(module: ModuleType, path: Path) -> Puzzle:
    if not hasattr(module, "PUZZLE_TEXT"):
        raise ValueError(f"Missing PUZZLE_TEXT in {path.name}")
    text = getattr(module, "PUZZLE_TEXT")
    if not isinstance(text, str) or not text.strip():
        raise ValueError(f"PUZZLE_TEXT must be a non-empty string in {path.name}")

    puzzle_id = getattr(module, "PUZZLE_ID", None)
    name = getattr(module, "PUZZLE_NAME", None)
    if type(puzzle_id) is not int or puzzle_id < 1:
        raise ValueError(f"{path.name} needs a PUZZLE_ID; the next free one is {next_puzzle_id(path.parent)}")
    if not isinstance(name, str) or not name.strip():
        raise ValueError(f"PUZZLE_NAME must be a non-empty string in {path.name}")
    expected = f"{puzzle_id:03d}_{name}.py"
    if path.name != expected:
        raise ValueError(f"{path.name} has PUZZLE_ID {puzzle_id} and PUZZLE_NAME {name!r}, so it should be named {expected}")

    title = getattr(module, "PUZZLE_TITLE", None)
    if title is not None and not isinstance(title, str):
        raise ValueError(f"PUZZLE_TITLE must be a string in {path.name}")

    version = getattr(module, "PUZZLE_VERSION", None)
    if version is not None and not isinstance(version, str):
        raise ValueError(f"PUZZLE_VERSION must be a string in {path.name}")

    metadata = _coerce_metadata(getattr(module, "PUZZLE_METADATA", None))

    return Puzzle(
        id=puzzle_id,
        name=name,
        title=title,
        version=version,
        text=text,
        metadata=metadata,
        path=path,
    )


def list_puzzle_paths(puzzle_dir: Path | None = None) -> list[Path]:
    root = puzzle_dir or _default_puzzle_dir()
    if not root.exists():
        return []
    return sorted(
        path
        for path in root.iterdir()
        if path.is_file() and path.suffix == ".py" and not path.name.startswith("_")
    )


def _split_stem(path: Path) -> tuple[int | None, str]:
    """(id, name) from a filename; the id is None if the file isn't numbered yet."""
    match = re.fullmatch(r"(\d+)_(.+)", path.stem)
    return (int(match[1]), match[2]) if match else (None, path.stem)


def list_puzzle_names(puzzle_dir: Path | None = None) -> list[str]:
    return [_split_stem(path)[1] for path in list_puzzle_paths(puzzle_dir)]


def next_puzzle_id(puzzle_dir: Path | None = None) -> int:
    return max((_split_stem(path)[0] or 0 for path in list_puzzle_paths(puzzle_dir)), default=0) + 1


def _load(path: Path) -> Puzzle:
    """Load one puzzle, refusing if another file claims its id. Other files are checked by filename only, so a
    half-written draft doesn't get in the way."""
    puzzle = _build_puzzle(_load_module(path), path)
    claimed = [p.name for p in list_puzzle_paths(path.parent) if p != path and _split_stem(p)[0] == puzzle.id]
    if claimed:
        raise ValueError(
            f"Puzzle id {puzzle.id} is claimed by both {path.name} and {', '.join(claimed)}. "
            f"Renumber the newer one; the next free id is {next_puzzle_id(path.parent)}"
        )
    return puzzle


def load_puzzle(name: str, puzzle_dir: Path | None = None) -> Puzzle:
    """Load a puzzle by name ("panopticon"), id ("1" or "001"), or filename without .py ("001_panopticon")."""
    paths = [
        path
        for path in list_puzzle_paths(puzzle_dir)
        if name in (path.stem, _split_stem(path)[1]) or (name.isdecimal() and int(name) == _split_stem(path)[0])
    ]
    if not paths:
        raise FileNotFoundError(f"Puzzle not found: {name}")
    if len(paths) > 1:
        raise ValueError(f"{name!r} matches more than one puzzle: {', '.join(path.name for path in paths)}")
    return _load(paths[0])


def load_all_puzzles(puzzle_dir: Path | None = None) -> Iterable[Puzzle]:
    for path in list_puzzle_paths(puzzle_dir):
        yield _load(path)
