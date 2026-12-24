"""Reads a project's source code without running or importing it."""

import ast
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

MODEL_FIELDS: dict[str, tuple[str, ...]] = {
    "MinimalSource": ("file_path", "first_character_index", "last_character_index"),
    "UnansweredQuestion": ("question_id", "question"),
    "AnsweredQuestion": ("question_id", "question", "sources", "answer"),
    "RagDataset": ("rag_questions",),
    "MinimalSearchResults": ("question_id", "question", "retrieved_sources"),
    "MinimalAnswer": ("question_id", "question", "retrieved_sources", "answer"),
    "StudentSearchResults": ("search_results", "k"),
    "StudentSearchResultsAndAnswer": ("search_results", "k"),
}
STARTS_PROGRAM = frozenset(
    {"run", "Popen", "call", "check_call", "check_output", "system", "popen", "getoutput"}
    | {"execv", "execve", "execvp", "execvpe", "execl", "execlp", "spawnv"}
    | {"create_subprocess_exec", "create_subprocess_shell", "import_module", "__import__"}
)


@dataclass(frozen=True)
class _Class:
    bases: tuple[str, ...]
    fields: frozenset[str]


def _last_name(node: ast.expr) -> str:
    if isinstance(node, ast.Subscript):
        return _last_name(node.value)
    if isinstance(node, ast.Attribute):
        return node.attr
    return node.id if isinstance(node, ast.Name) else ""


class ProjectSource:
    """All parsed Python files under `src/`."""

    def __init__(self, root: Path) -> None:
        self.texts: dict[str, str] = {}
        self._trees: dict[str, ast.Module] = {}
        for path in sorted((root / "src").rglob("*.py")):
            name = path.relative_to(root).as_posix()
            try:
                self.texts[name] = path.read_text(encoding="utf-8")
                self._trees[name] = ast.parse(self.texts[name])
            except (OSError, ValueError, SyntaxError, RecursionError):
                continue
        self._classes: dict[str, list[_Class]] = {}
        self._base_models = {"BaseModel"}
        for _, node in self._nodes():
            if isinstance(node, ast.ClassDef):
                self._classes.setdefault(node.name, []).append(self._describe(node))
            elif isinstance(node, ast.ImportFrom) and node.module == "pydantic":
                self._base_models |= {
                    alias.asname or alias.name for alias in node.names if alias.name == "BaseModel"
                }

    def _nodes(self) -> Iterator[tuple[str, ast.AST]]:
        for name, tree in self._trees.items():
            for node in ast.walk(tree):
                yield name, node

    @staticmethod
    def _describe(node: ast.ClassDef) -> _Class:
        fields = {
            item.target.id
            for item in node.body
            if isinstance(item, ast.AnnAssign) and isinstance(item.target, ast.Name)
        }
        return _Class(tuple(_last_name(base) for base in node.bases), frozenset(fields))

    def _resolve(self, name: str, visiting: frozenset[str] = frozenset()) -> tuple[bool, set[str]]:
        """Return whether a class is a pydantic model, and its own and inherited fields."""
        is_model, fields = False, set[str]()
        if name in visiting:
            return is_model, fields
        for found in self._classes.get(name, []):
            fields |= found.fields
            for base in found.bases:
                base_is_model, base_fields = self._resolve(base, visiting | {name})
                is_model = is_model or base_is_model or base in self._base_models
                fields |= base_fields
        return is_model, fields

    def model_problems(self) -> dict[str, str]:
        """Return what is wrong with each of the subject's models; empty if all is well."""
        problems: dict[str, str] = {}
        for name, required in MODEL_FIELDS.items():
            if name not in self._classes:
                problems[name] = "not found"
                continue
            is_model, fields = self._resolve(name)
            missing = [field for field in required if field not in fields]
            if not is_model:
                problems[name] = "not a pydantic model"
            elif missing:
                problems[name] = "missing " + ", ".join(missing)
        return problems

    def imports(self, package: str) -> bool:
        """Tell whether any file imports a package or a part of it."""
        for _, node in self._nodes():
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0:
                names = [node.module or ""]
            else:
                continue
            if any(name.split(".")[0] == package for name in names):
                return True
        return False

    def moulinette_uses(self) -> list[str]:
        """Return places that import or start the moulinette, not ones that mention it."""
        places = ["import"] if self.imports("moulinette") else []
        for name, node in self._nodes():
            if not isinstance(node, ast.Call) or _last_name(node.func) not in STARTS_PROGRAM:
                continue
            texts = (
                part.value
                for part in ast.walk(node)
                if isinstance(part, ast.Constant) and isinstance(part.value, str)
            )
            if any("moulinette" in text.lower() for text in texts):
                places.append(f"{name}:{node.lineno}")
        return places

    def missing_docstrings(self) -> tuple[list[str], int]:
        """Return functions and classes without a docstring, and how many there are in all."""
        missing: list[str] = []
        total = 0
        for name, node in self._nodes():
            if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
                total += 1
                if ast.get_docstring(node) is None:
                    missing.append(f"{name}: {node.name}")
        return missing, total
