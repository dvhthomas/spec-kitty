

# --- Direct-dependency declaration guard -------------------------------------
# A package must declare every third-party module it imports directly, instead
# of relying on a transitive dependency happening to provide it. `click` was
# imported in specify_cli/cli/helpers.py but only reached the environment via
# typer's transitive dependency; resolvers that excluded it produced
# `ModuleNotFoundError: No module named 'click'` at console-script startup.
import ast

SRC_PACKAGE = PROJECT_ROOT / "src" / "specify_cli"

# Import names whose PyPI distribution name differs from the import name.
IMPORT_TO_DISTRIBUTION = {"yaml": "pyyaml"}


def _normalize(name: str) -> str:
    """Normalize a distribution/import name per PEP 503 (case- and -/_/. -insensitive)."""
    return re.sub(r"[-_.]+", "-", name).lower()


def _declared_distributions() -> set[str]:
    declared = set()
    for spec in _iter_dependencies(_load_pyproject()):
        # Strip version constraints, extras, and environment markers.
        bare = re.split(r"[<>=!~;\[\s]", spec.strip(), maxsplit=1)[0]
        declared.add(_normalize(bare))
    return declared


def _source_third_party_imports() -> set[str]:
    stdlib = set(sys.stdlib_module_names)
    tops: set[str] = set()
    for path in SRC_PACKAGE.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    tops.add(alias.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                tops.add(node.module.split(".")[0])
    return {t for t in tops if t not in stdlib and t != "specify_cli"}


def test_direct_imports_are_declared_dependencies() -> None:
    """Every third-party module imported by the package must be a declared dependency.

    Guards against shipping a console script that crashes with ModuleNotFoundError
    when a resolver does not happen to install a transitive provider.
    """
    declared = _declared_distributions()
    undeclared = sorted(
        imp
        for imp in _source_third_party_imports()
        if _normalize(IMPORT_TO_DISTRIBUTION.get(imp, imp)) not in declared
    )
    assert not undeclared, (
        "Undeclared third-party imports (add them to [project].dependencies in "
        f"pyproject.toml): {undeclared}"
    )
