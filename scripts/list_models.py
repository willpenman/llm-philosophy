"""List supported models grouped by provider, with release and announced shutdown dates."""

from __future__ import annotations

from collections import defaultdict

from src.models import ModelSpec, all_models, display_names, retiring_models


def _line(spec: ModelSpec) -> str:
    name = spec.model if spec.model == spec.display_name else f"{spec.model} ({spec.display_name})"
    notes = []
    if spec.release_date:
        notes.append(f"released {spec.release_date}")
    if spec.shutdown_date:
        notes.append(f"shuts down {spec.shutdown_date}")
    return f"- {name}" + (f"  [{'; '.join(notes)}]" if notes else "")


def main() -> None:
    specs = all_models(include_unreachable=True)
    grouped: dict[str, list[ModelSpec]] = defaultdict(list)
    unreachable: list[ModelSpec] = []
    for spec in specs:
        if spec.unreachable:
            unreachable.append(spec)
        else:
            grouped[display_names(spec.provider, spec.model, spec.runner_provider)[1]].append(spec)

    for provider in sorted(grouped):
        print(provider)
        for spec in grouped[provider]:
            print(_line(spec))

    retiring = retiring_models()
    if retiring:
        print("\nRetiring (archive these first: --model RETIRING)")
        for spec in sorted(retiring, key=lambda s: (s.shutdown_date or "", s.model)):
            print(_line(spec))

    if unreachable:
        print("\nUnreachable ⚠ (responses kept; can't run)")
        for spec in unreachable:
            print(_line(spec))

    reachable = len(specs) - len(unreachable)
    print(f"\nTotal: {reachable} reachable, {len(unreachable)} unreachable")


if __name__ == "__main__":
    main()
