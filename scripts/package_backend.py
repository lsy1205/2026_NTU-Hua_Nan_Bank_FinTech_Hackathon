"""Build a local ZIP from source plus a pre-provisioned dependency directory.

Does not install packages, deploy, seed data, or contact AWS.
"""

import argparse
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]


def package(output, dependencies):
    dependencies = dependencies.resolve()
    if not (dependencies / "jsonschema" / "__init__.py").is_file():
        raise ValueError("Dependencies directory must contain a complete Python 3.12 jsonschema installation and dependencies")
    entries = {}
    for path in (ROOT / "backend").rglob("*.py"):
        rel = path.relative_to(ROOT)
        if path.is_symlink() or "tests" in rel.parts or "__pycache__" in rel.parts:
            continue
        # Preserve Lab: package only the product namespaces and B's future module.
        if len(rel.parts) > 2 and rel.parts[1] not in {"api", "agent", "models", "services", "repositories", "financial"}:
            continue
        entries[str(rel)] = path
    for path in (ROOT / "contracts").rglob("*"):
        if path.is_file() and not path.is_symlink() and path.suffix in (".json", ".yaml"):
            entries[str(path.relative_to(ROOT))] = path
    for path in dependencies.rglob("*"):
        rel = path.relative_to(dependencies)
        if (not path.is_file() or path.is_symlink() or any(part.startswith(".") or part == "__pycache__" for part in rel.parts)
                or path.suffix in (".pyc", ".pyo")):
            continue
        if rel.parts[0] in {"backend", "contracts"}:
            raise ValueError("Dependency directory conflicts with product namespaces")
        entries[str(rel)] = path
    output = output.resolve()
    if output in entries.values():
        raise ValueError("ZIP output cannot overwrite an input file")
    output.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(output, "w", compression=ZIP_DEFLATED) as archive:
        for name, path in sorted(entries.items()):
            archive.write(path, name)
    return len(entries)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dependencies-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path("/tmp/finflow-api.zip"))
    args = parser.parse_args()
    try:
        count = package(args.output, args.dependencies_dir)
    except ValueError as exc:
        parser.exit(1, f"{exc}\n")
    print(f"Packaged {count} files: {args.output}")
    print("Handler: backend.api.lambda_handler.lambda_handler; cloud readiness gates still apply.")


if __name__ == "__main__":
    main()
