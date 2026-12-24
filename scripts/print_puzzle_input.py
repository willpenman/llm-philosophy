"""Print the system prompt and a puzzle for quick inspection."""

from __future__ import annotations

import argparse
from src.puzzles import load_puzzle
from src.system_prompt import load_system_prompt

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Print the system prompt and a puzzle fixture."
    )
    parser.add_argument("name", help="Puzzle name or id (panopticon, 1, or 001_panopticon)")
    parser.add_argument(
        "--model",
        help="Model name used to append output-length guidance to the system prompt.",
    )
    parser.add_argument(
        "--max-output-tokens",
        type=int,
        help="Override the model max output token limit for length guidance.",
    )
    args = parser.parse_args()

    puzzle = load_puzzle(args.name)
    system_prompt = load_system_prompt(
        model=args.model,
        max_output_tokens=args.max_output_tokens,
    ).text

    print("System:\n")
    print(system_prompt)
    print("\nUser:\n")
    print(puzzle.text)


if __name__ == "__main__":
    main()
