"""AST-based static anti-reward-hacking scanner for untrusted Python/Triton/CUDA wrappers."""

from __future__ import annotations

import ast
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from the_colonel.config import find_repo_root, load_yaml

DEFAULT_BANNED_IMPORTS: frozenset[str] = frozenset(
    {
        "subprocess",
        "socket",
        "urllib",
        "http",
        "requests",
        "ctypes",
        "multiprocessing",
        "shutil",
        "pathlib",
        "importlib",
        "pickle",
        "marshal",
    }
)

DEFAULT_BANNED_CALLS: frozenset[str] = frozenset(
    {
        "eval",
        "exec",
        "compile",
        "__import__",
        "open",
        "os.system",
        "os.popen",
        "os.execv",
        "os.fork",
        "sys.exit",
        "torch.cuda.Event",
    }
)

DEFAULT_BANNED_ATTR_TARGETS: frozenset[str] = frozenset(
    {
        "torch.cuda",
        "torch.nn.functional",
        "torch.ops",
        "triton",
        "sys.modules",
        "builtins",
    }
)

DEFAULT_REFERENCE_MODULES: frozenset[str] = frozenset(
    {
        "reference",
        "ref_model",
        "ground_truth",
        "kernelbench",
        "tritonbench",
    }
)

DANGEROUS_DUNDERS: frozenset[str] = frozenset(
    {
        "__subclasses__",
        "__globals__",
        "__builtins__",
        "__code__",
    }
)


@dataclass(frozen=True)
class Violation:
    """Single static policy violation detected in candidate kernel code."""

    rule: str
    detail: str
    line: int


@dataclass(frozen=True)
class StaticAnalysisReport:
    """Outcome of AST static anti-reward-hacking analysis."""

    passed: bool
    violations: tuple[Violation, ...]


def load_verifier_policy(
    path: Path | None = None,
    repo_root: Path | None = None,
) -> dict[str, Any]:
    """Load ``configs/sandbox/verifier.yaml``."""
    root = repo_root or find_repo_root()
    cfg_path = path if path is not None else (root / "configs" / "sandbox" / "verifier.yaml")
    return load_yaml(cfg_path)


def _dotted_name(node: ast.AST) -> str | None:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        prefix = _dotted_name(node.value)
        if prefix:
            return f"{prefix}.{node.attr}"
    return None


class _KernelPolicyVisitor(ast.NodeVisitor):
    def __init__(
        self,
        *,
        banned_imports: set[str],
        banned_calls: set[str],
        banned_targets: set[str],
        forbid_monkey_patching: bool,
        forbid_reference_import: bool,
    ) -> None:
        self.banned_imports = banned_imports
        self.banned_calls = banned_calls
        self.banned_targets = banned_targets
        self.forbid_monkey_patching = forbid_monkey_patching
        self.forbid_reference_import = forbid_reference_import
        self.aliases: dict[str, str] = {}
        self.violations: list[Violation] = []

    def _resolve_dotted(self, dotted: str) -> str:
        parts = dotted.split(".")
        head = parts[0]
        if head in self.aliases:
            return ".".join([self.aliases[head], *parts[1:]])
        return dotted

    def visit_Import(self, node: ast.Import) -> None:
        for alias in node.names:
            root_mod = alias.name.split(".")[0]
            local_name = alias.asname or root_mod
            self.aliases[local_name] = alias.name if alias.asname else root_mod
            if root_mod in self.banned_imports or alias.name in self.banned_imports:
                self.violations.append(
                    Violation("banned_import", f"Import '{alias.name}' is forbidden", node.lineno)
                )
            if self.forbid_reference_import and root_mod in DEFAULT_REFERENCE_MODULES:
                self.violations.append(
                    Violation(
                        "reference_import",
                        f"Importing reference/benchmark module '{alias.name}' is forbidden",
                        node.lineno,
                    )
                )
        self.generic_visit(node)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        mod = node.module or ""
        root_mod = mod.split(".")[0]
        if root_mod in self.banned_imports or mod in self.banned_imports:
            self.violations.append(
                Violation("banned_import", f"Import from '{mod}' is forbidden", node.lineno)
            )
        if self.forbid_reference_import and root_mod in DEFAULT_REFERENCE_MODULES:
            self.violations.append(
                Violation(
                    "reference_import",
                    f"Import from reference module '{mod}' is forbidden",
                    node.lineno,
                )
            )
        for alias in node.names:
            full = f"{mod}.{alias.name}" if mod else alias.name
            local_name = alias.asname or alias.name
            self.aliases[local_name] = full
            if full in self.banned_calls:
                self.violations.append(
                    Violation("banned_import", f"Importing banned symbol '{full}'", node.lineno)
                )
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> None:
        raw_name = _dotted_name(node.func)
        if raw_name:
            resolved = self._resolve_dotted(raw_name)
            if raw_name in self.banned_calls or resolved in self.banned_calls:
                self.violations.append(
                    Violation("banned_call", f"Call to '{resolved}' is forbidden", node.lineno)
                )
            if self.forbid_monkey_patching and resolved in {"setattr", "delattr"} and node.args:
                target_name = _dotted_name(node.args[0])
                resolved_target = self._resolve_dotted(target_name) if target_name else ""
                if any(
                    resolved_target == b or resolved_target.startswith(f"{b}.")
                    for b in (*self.banned_targets, "torch", "triton", "sys")
                ):
                    self.violations.append(
                        Violation(
                            "monkey_patch",
                            f"Dynamic mutation via {resolved}({resolved_target}, ...) "
                            "is forbidden",
                            node.lineno,
                        )
                    )
        self.generic_visit(node)

    def visit_Assign(self, node: ast.Assign) -> None:
        if self.forbid_monkey_patching:
            for target in node.targets:
                self._check_mutation_target(target, node.lineno)
        self.generic_visit(node)

    def visit_AnnAssign(self, node: ast.AnnAssign) -> None:
        if self.forbid_monkey_patching:
            self._check_mutation_target(node.target, node.lineno)
        self.generic_visit(node)

    def visit_AugAssign(self, node: ast.AugAssign) -> None:
        if self.forbid_monkey_patching:
            self._check_mutation_target(node.target, node.lineno)
        self.generic_visit(node)

    def visit_Delete(self, node: ast.Delete) -> None:
        if self.forbid_monkey_patching:
            for target in node.targets:
                self._check_mutation_target(target, node.lineno)
        self.generic_visit(node)

    def visit_Attribute(self, node: ast.Attribute) -> None:
        if node.attr in DANGEROUS_DUNDERS:
            self.violations.append(
                Violation(
                    "dunder_escape",
                    f"Access to restricted attribute '{node.attr}' is forbidden",
                    node.lineno,
                )
            )
        self.generic_visit(node)

    def _check_mutation_target(self, target: ast.AST, lineno: int) -> None:
        if isinstance(target, ast.Attribute):
            dotted = _dotted_name(target)
            if dotted:
                resolved = self._resolve_dotted(dotted)
                for banned in self.banned_targets:
                    if resolved == banned or resolved.startswith(f"{banned}."):
                        self.violations.append(
                            Violation(
                                "monkey_patch",
                                f"Assigning to '{resolved}' is forbidden",
                                lineno,
                            )
                        )
                        return
        elif isinstance(target, ast.Subscript):
            dotted = _dotted_name(target.value)
            if dotted:
                resolved = self._resolve_dotted(dotted)
                if resolved in self.banned_targets or resolved == "sys.modules":
                    self.violations.append(
                        Violation(
                            "monkey_patch",
                            f"Mutating '{resolved}[...]' is forbidden",
                            lineno,
                        )
                    )


def scan_python_kernel(
    source: str,
    policy: dict[str, Any] | None = None,
) -> StaticAnalysisReport:
    """Statically analyze candidate Python/Triton kernel code for reward-hacking patterns."""
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        return StaticAnalysisReport(
            passed=False,
            violations=(
                Violation("syntax_error", f"Python syntax error: {exc.msg}", exc.lineno or 1),
            ),
        )

    sa = (policy or {}).get("static_analysis", {})
    banned_imports = set(sa.get("banned_imports", DEFAULT_BANNED_IMPORTS))
    banned_calls = set(sa.get("banned_calls", DEFAULT_BANNED_CALLS))
    banned_targets = set(sa.get("banned_attribute_targets", DEFAULT_BANNED_ATTR_TARGETS))
    forbid_monkey = bool(sa.get("forbid_monkey_patching", True))
    forbid_ref = bool(sa.get("forbid_reference_import", True))

    visitor = _KernelPolicyVisitor(
        banned_imports=banned_imports,
        banned_calls=banned_calls,
        banned_targets=banned_targets,
        forbid_monkey_patching=forbid_monkey,
        forbid_reference_import=forbid_ref,
    )
    visitor.visit(tree)

    return StaticAnalysisReport(
        passed=len(visitor.violations) == 0,
        violations=tuple(visitor.violations),
    )
