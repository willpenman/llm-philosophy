"""List puzzle ids and names with their current version and title."""

from __future__ import annotations

from src.puzzles import load_all_puzzles


def main() -> None:
    for puzzle in load_all_puzzles():
        print(f"{puzzle.id:03d}  {puzzle.name}  v{puzzle.version}  {puzzle.title or ''}".rstrip())


if __name__ == "__main__":
    main()
