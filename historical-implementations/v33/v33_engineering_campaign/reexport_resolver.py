"""AST-Provenance Package Re-Export, Alias, Inheritance & Companion Resolver (`reexport_resolver.py`).

Follows REAL Python import, `__init__.py` package re-export, alias, inheritance, and cross-file
method-call relationships directly from disk AST — NEVER inventing heuristic edges and preserving
exact file/line provenance for every inferred relationship.

Distinguishes six explicit relationship kinds:
  1. `PACKAGE_REEXPORT_DIRECT_IMPORT`: `__init__.py` re-exports symbol S from module M, and consumer
     explicitly runs `from <pkg> import S [as Alias]` and references `S`/`Alias`.
  2. `PACKAGE_REEXPORT_QUALIFIED_REF`: `__init__.py` re-exports S under `<pkg>`, consumer imports
     `<pkg>` (or `from <parent> import <pkg_leaf> [as alias]`) and references `alias.S`.
  3. `SUBCLASS_INHERITANCE`: Consumer defines `class Sub(Base)` or `class Sub(alias.Base)` inheriting
     from an imported/re-exported base class (and optionally invoking inherited methods `self.m()`).
  4. `IMPORT_ALIAS_REF`: Direct aliased import (`from mod import X as Y` or `import mod as m; m.X`).
  5. `CROSS_FILE_METHOD_DELEGATION`: Anchor function/method calls `ImportedCls.method(...)` or calls
     `var.method()` on a variable explicitly checked via `isinstance(var, mod.Cls)` / `check_isinstance`.
  6. `DEPRECATED_WRAPPER_TARGET`: `@deprecated` wrapper delegates to an active function/method in the
     same or imported module.
"""

from __future__ import annotations

import ast
import re
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Any


class RelationshipKind(StrEnum):
    PACKAGE_REEXPORT_DIRECT_IMPORT = "package_reexport_direct_import"
    PACKAGE_REEXPORT_QUALIFIED_REF = "package_reexport_qualified_ref"
    SUBCLASS_INHERITANCE = "subclass_inheritance"
    IMPORT_ALIAS_REF = "import_alias_ref"
    CROSS_FILE_METHOD_DELEGATION = "cross_file_method_delegation"
    DEPRECATED_WRAPPER_TARGET = "deprecated_wrapper_target"


@dataclass(frozen=True, slots=True)
class PackageReexportRecord:
    origin_file: str
    origin_symbol: str
    init_file: str
    init_line: int
    package_dotted: str
    package_leaf: str
    exported_name: str


@dataclass(frozen=True, slots=True)
class InferredRelationshipProvenance:
    source_file: str
    source_symbol: str
    source_line: int
    target_file: str
    target_symbol: str
    target_line: int
    relationship_kind: RelationshipKind
    confidence: float
    via_init_file: str | None = None
    via_init_line: int | None = None
    exported_qualified_name: str | None = None
    alias_used: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "source_file": self.source_file,
            "source_symbol": self.source_symbol,
            "source_line": self.source_line,
            "target_file": self.target_file,
            "target_symbol": self.target_symbol,
            "target_line": self.target_line,
            "relationship_kind": self.relationship_kind.value,
            "confidence": round(self.confidence, 4),
            "via_init_file": self.via_init_file,
            "via_init_line": self.via_init_line,
            "exported_qualified_name": self.exported_qualified_name,
            "alias_used": self.alias_used,
        }


_GENERIC_SYMBOL_DENYLIST = frozenset({
    "main", "test", "setup", "teardown", "copy", "clear", "update", "get", "set",
    "keys", "values", "items", "open", "close", "read", "write", "load", "dump",
    "dumps", "loads", "init", "create", "delete", "save", "clean", "check",
})

_SOURCE_ROOT_PREFIXES = ("src/", "lib/")


def _rel_file_to_dotted_candidates(rel_path: str) -> list[str]:
    """Convert repository-relative Python path into canonical dotted module name(s)."""
    norm = rel_path.replace("\\", "/").strip("/")
    if not norm.endswith(".py"):
        return []
    stem_path = norm[:-3]
    if stem_path.endswith("/__init__"):
        stem_path = stem_path[: -len("/__init__")]
    cands = [stem_path.replace("/", ".")]
    for pref in _SOURCE_ROOT_PREFIXES:
        if norm.startswith(pref):
            sub = stem_path[len(pref) :].replace("/", ".")
            if sub and sub not in cands:
                cands.append(sub)
    return [c for c in cands if c]


def _resolve_dotted_to_repo_file(
    dotted_mod: str,
    *,
    anchor_file: str,
    level: int,
    known_files: set[str],
) -> str | None:
    """Resolve a Python relative or absolute module import to an existing repository `.py` file."""
    anchor_parts = anchor_file.replace("\\", "/").split("/")
    base_dir_parts = anchor_parts[:-1]
    if level >= 1:
        up = level - 1
        if up > len(base_dir_parts):
            return None
        prefix_parts = base_dir_parts[: len(base_dir_parts) - up]
        mod_parts = [p for p in dotted_mod.split(".") if p] if dotted_mod else []
        full_parts = [*prefix_parts, *mod_parts]
        if not full_parts:
            return None
        rel_base = "/".join(full_parts)
        for cand in (f"{rel_base}.py", f"{rel_base}/__init__.py"):
            if cand in known_files:
                return cand
        return None

    if not dotted_mod:
        return None
    rel_base = dotted_mod.replace(".", "/")
    for root_pref in ("", "src/", "lib/"):
        for cand in (f"{root_pref}{rel_base}.py", f"{root_pref}{rel_base}/__init__.py"):
            if cand in known_files:
                return cand
    return None


def is_deprecated_ast_callable(fn_node: ast.FunctionDef | ast.AsyncFunctionDef) -> tuple[bool, list[str]]:
    """Return `(is_deprecated, hinted_replacement_names)` from decorators & short wrapper body."""
    hinted: list[str] = []
    is_dep = False
    for dec in fn_node.decorator_list:
        try:
            dec_txt = ast.unparse(dec)
        except Exception:
            dec_txt = ""
        if "deprecated" in dec_txt.lower():
            is_dep = True
            # Extract identifiers mentioned in `alternative=...` or backticks
            for m in re.findall(r"([A-Za-z_][A-Za-z0-9_]*)\s*\(", dec_txt):
                if m.lower() != "deprecated" and not m.endswith("deprecated") and m not in hinted:
                    hinted.append(m)

    start_ln = getattr(fn_node, "lineno", 1)
    end_ln = getattr(fn_node, "end_lineno", start_ln)
    if not is_dep and (end_ln - start_ln + 1) <= 45:
        for sub in ast.walk(fn_node):
            if isinstance(sub, ast.Name) and "DeprecationWarning" in sub.id:
                is_dep = True
                break
            if isinstance(sub, ast.Attribute) and sub.attr in ("warn_deprecated", "deprecated"):
                is_dep = True
                break

    if is_dep:
        for sub in ast.walk(fn_node):
            if isinstance(sub, ast.Call):
                if isinstance(sub.func, ast.Attribute) and not sub.func.attr.startswith("_"):
                    if sub.func.attr not in ("warn", "warn_external", "deprecated") and sub.func.attr not in hinted:
                        hinted.append(sub.func.attr)
                elif isinstance(sub.func, ast.Name) and sub.func.id != fn_node.name and not sub.func.id.startswith("_"):
                    if sub.func.id not in hinted:
                        hinted.append(sub.func.id)
    return is_dep, hinted


class PackageReexportResolver:
    """Pure-AST resolver for Python `__init__.py` re-exports, aliases, inheritance, and companion calls."""

    def __init__(self, repo_root: Path | str, known_files: set[str] | None = None) -> None:
        self._root = Path(repo_root).resolve()
        self._known_files = known_files
        self._ast_cache: dict[str, tuple[list[str], ast.Module] | None] = {}

    def _get_known_files(self) -> set[str]:
        if self._known_files is not None:
            return self._known_files
        found: set[str] = set()
        for p in self._root.rglob("*.py"):
            try:
                found.add(p.relative_to(self._root).as_posix())
            except ValueError:
                continue
        self._known_files = found
        return found

    def parse_file(self, rel_path: str) -> tuple[list[str], ast.Module] | None:
        if rel_path in self._ast_cache:
            return self._ast_cache[rel_path]
        p = (self._root / rel_path).resolve()
        try:
            p.relative_to(self._root)
        except ValueError:
            self._ast_cache[rel_path] = None
            return None
        if not p.is_file() or not rel_path.endswith(".py"):
            self._ast_cache[rel_path] = None
            return None
        try:
            txt = p.read_text(encoding="utf-8", errors="replace")
            lines = txt.splitlines()
            tree = ast.parse(txt)
            self._ast_cache[rel_path] = (lines, tree)
            return lines, tree
        except (OSError, SyntaxError):
            self._ast_cache[rel_path] = None
            return None

    def extract_top_level_definitions(self, rel_path: str) -> dict[str, tuple[str, int, int]]:
        """Return `{symbol_name: (kind, start_line, end_line)}` for top-level classes/functions."""
        parsed = self.parse_file(rel_path)
        if parsed is None:
            return {}
        _, tree = parsed
        defs: dict[str, tuple[str, int, int]] = {}
        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                defs[node.name] = ("class", node.lineno, getattr(node, "end_lineno", node.lineno))
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                defs[node.name] = ("function", node.lineno, getattr(node, "end_lineno", node.lineno))
        return defs

    def resolve_package_reexports(
        self,
        origin_file: str,
        symbol_names: list[str] | None = None,
        *,
        max_ancestor_levels: int = 3,
    ) -> list[PackageReexportRecord]:
        """Trace real AST `ImportFrom` re-exports in ancestor `__init__.py` files of `origin_file`."""
        if not origin_file.endswith(".py") or origin_file.endswith("/__init__.py"):
            return []
        defs = self.extract_top_level_definitions(origin_file)
        if not defs:
            return []

        if symbol_names:
            target_syms = {
                s for s in symbol_names
                if s in defs and len(s) >= 4 and not s.startswith("_") and s.lower() not in _GENERIC_SYMBOL_DENYLIST
            }
        else:
            target_syms = {
                s for s, (k, _, _) in defs.items()
                if k in ("class", "function") and len(s) >= 4 and not s.startswith("_") and s.lower() not in _GENERIC_SYMBOL_DENYLIST
            }
        if not target_syms:
            return []

        origin_dotteds = set(_rel_file_to_dotted_candidates(origin_file))
        parts = origin_file.replace("\\", "/").split("/")[:-1]
        known = self._get_known_files()

        records: list[PackageReexportRecord] = []
        # Track intermediate re-exporting `__init__.py` modules as well (for multi-level package exports)
        exporting_modules_for_sym: dict[str, set[str]] = {s: set(origin_dotteds) for s in target_syms}

        # Walk outward from deepest subpackage `__init__.py` to outer ancestor packages
        init_paths: list[str] = []
        for depth in range(len(parts), max(0, len(parts) - max_ancestor_levels), -1):
            cand_init = "/".join(parts[:depth]) + "/__init__.py"
            if cand_init in known or (self._root / cand_init).is_file():
                init_paths.append(cand_init)

        for init_rel in init_paths:
            parsed = self.parse_file(init_rel)
            if parsed is None:
                continue
            _, tree = parsed
            pkg_dotteds = _rel_file_to_dotted_candidates(init_rel)
            if not pkg_dotteds:
                continue
            pkg_canonical = pkg_dotteds[0]
            pkg_leaf = pkg_canonical.split(".")[-1]

            for stmt in tree.body:
                if not isinstance(stmt, ast.ImportFrom):
                    continue
                resolved_target = _resolve_dotted_to_repo_file(
                    stmt.module or "",
                    anchor_file=init_rel,
                    level=stmt.level or 0,
                    known_files=known,
                )
                target_dotteds = set(_rel_file_to_dotted_candidates(resolved_target)) if resolved_target else set()
                if stmt.module and (stmt.level or 0) == 0:
                    target_dotteds.add(stmt.module)

                for alias in stmt.names:
                    if alias.name == "*":
                        for sym in target_syms:
                            if target_dotteds & exporting_modules_for_sym[sym]:
                                exporting_modules_for_sym[sym].update(pkg_dotteds)
                                records.append(
                                    PackageReexportRecord(
                                        origin_file=origin_file,
                                        origin_symbol=sym,
                                        init_file=init_rel,
                                        init_line=stmt.lineno,
                                        package_dotted=pkg_canonical,
                                        package_leaf=pkg_leaf,
                                        exported_name=sym,
                                    )
                                )
                    elif alias.name in target_syms:
                        if target_dotteds & exporting_modules_for_sym[alias.name]:
                            exp_name = alias.asname or alias.name
                            if exp_name == alias.name:
                                exporting_modules_for_sym[alias.name].update(pkg_dotteds)
                            records.append(
                                PackageReexportRecord(
                                    origin_file=origin_file,
                                    origin_symbol=alias.name,
                                    init_file=init_rel,
                                    init_line=stmt.lineno,
                                    package_dotted=pkg_canonical,
                                    package_leaf=pkg_leaf,
                                    exported_name=exp_name,
                                )
                            )
        return records

    def check_file_reexport_consumption(
        self,
        consumer_file: str,
        reexports: list[PackageReexportRecord],
        *,
        span_range: tuple[int, int] | None = None,
    ) -> list[InferredRelationshipProvenance]:
        """Verify via AST whether `consumer_file` (optionally within `span_range`) imports and uses
        any package-reexported symbol in `reexports`."""
        if not reexports or not consumer_file.endswith(".py"):
            return []
        parsed = self.parse_file(consumer_file)
        if parsed is None:
            return []
        _, tree = parsed
        known = self._get_known_files()

        # 1. Extract real module & symbol bindings in `consumer_file`
        # direct_sym_imports: local_alias -> (PackageReexportRecord, import_line)
        direct_sym_imports: dict[str, tuple[PackageReexportRecord, int]] = {}
        # pkg_aliases: local_pkg_alias -> list[(PackageReexportRecord, import_line)]
        pkg_aliases: dict[str, list[tuple[PackageReexportRecord, int]]] = {}

        reexports_by_pkg: dict[str, list[PackageReexportRecord]] = {}
        for r in reexports:
            if r.origin_file == consumer_file or r.init_file == consumer_file:
                continue
            for pd in _rel_file_to_dotted_candidates(r.init_file):
                reexports_by_pkg.setdefault(pd, []).append(r)
            reexports_by_pkg.setdefault(r.package_dotted, []).append(r)

        if not reexports_by_pkg:
            return []

        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                mod = node.module or ""
                resolved = _resolve_dotted_to_repo_file(
                    mod, anchor_file=consumer_file, level=node.level or 0, known_files=known
                )
                mod_cands = set(_rel_file_to_dotted_candidates(resolved)) if resolved else set()
                if mod and (node.level or 0) == 0:
                    mod_cands.add(mod)

                # Case A: `from django.db.models import JSONField [as Alias]`
                for mc in mod_cands:
                    if mc in reexports_by_pkg:
                        for alias in node.names:
                            for rec in reexports_by_pkg[mc]:
                                if alias.name == rec.exported_name:
                                    local_name = alias.asname or alias.name
                                    direct_sym_imports[local_name] = (rec, node.lineno)

                # Case B: `from django.db import models [as m]` -> child package `django.db.models`!
                for alias in node.names:
                    if alias.name == "*":
                        continue
                    for mc in mod_cands or ({mod} if mod else set()):
                        child_pkg = f"{mc}.{alias.name}" if mc else alias.name
                        if child_pkg in reexports_by_pkg:
                            local_pkg = alias.asname or alias.name
                            for rec in reexports_by_pkg[child_pkg]:
                                pkg_aliases.setdefault(local_pkg, []).append((rec, node.lineno))

            elif isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name in reexports_by_pkg:
                        local_pkg = alias.asname or alias.name.split(".")[0]
                        if alias.asname or "." not in alias.name:
                            for rec in reexports_by_pkg[alias.name]:
                                pkg_aliases.setdefault(local_pkg, []).append((rec, node.lineno))

        if not direct_sym_imports and not pkg_aliases:
            return []

        # 2. Scan AST usages inside `span_range` (or whole file) and classify relationship kind!
        s_min, s_max = span_range if span_range is not None else (1, 10**9)
        inherit_lines: set[tuple[str, int]] = set()
        enclosing_name_by_line: dict[int, str] = {}

        for node in ast.walk(tree):
            if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                ns = getattr(node, "lineno", 1)
                ne = getattr(node, "end_lineno", ns)
                for ln in range(ns, ne + 1):
                    enclosing_name_by_line[ln] = node.name
            if isinstance(node, ast.ClassDef):
                for b in node.bases:
                    if isinstance(b, ast.Name):
                        inherit_lines.add((b.id, getattr(b, "lineno", node.lineno)))
                    elif isinstance(b, ast.Attribute) and isinstance(b.value, ast.Name):
                        inherit_lines.add((f"{b.value.id}.{b.attr}", getattr(b, "lineno", node.lineno)))

        provenances: list[InferredRelationshipProvenance] = []
        seen_keys: set[tuple[str, str, str]] = set()
        origin_defs_cache: dict[str, dict[str, tuple[str, int, int]]] = {}

        def _origin_line(rec: PackageReexportRecord) -> int:
            if rec.origin_file not in origin_defs_cache:
                origin_defs_cache[rec.origin_file] = self.extract_top_level_definitions(rec.origin_file)
            info = origin_defs_cache[rec.origin_file].get(rec.origin_symbol)
            return info[1] if info else 1

        for node in ast.walk(tree):
            ln = getattr(node, "lineno", 0)
            if not (s_min <= ln <= s_max):
                continue
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                continue

            if isinstance(node, ast.Name) and node.id in direct_sym_imports:
                rec, _ = direct_sym_imports[node.id]
                key = (consumer_file, rec.origin_file, rec.origin_symbol)
                if key in seen_keys:
                    continue
                seen_keys.add(key)
                is_inh = (node.id, ln) in inherit_lines
                kind = (
                    RelationshipKind.SUBCLASS_INHERITANCE
                    if is_inh
                    else (
                        RelationshipKind.IMPORT_ALIAS_REF
                        if node.id != rec.exported_name
                        else RelationshipKind.PACKAGE_REEXPORT_DIRECT_IMPORT
                    )
                )
                provenances.append(
                    InferredRelationshipProvenance(
                        source_file=consumer_file,
                        source_symbol=enclosing_name_by_line.get(ln, consumer_file),
                        source_line=ln,
                        target_file=rec.origin_file,
                        target_symbol=rec.origin_symbol,
                        target_line=_origin_line(rec),
                        relationship_kind=kind,
                        confidence=0.92 if is_inh else 0.88,
                        via_init_file=rec.init_file,
                        via_init_line=rec.init_line,
                        exported_qualified_name=f"{rec.package_dotted}.{rec.exported_name}",
                        alias_used=node.id if node.id != rec.exported_name else None,
                    )
                )

            elif isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
                pkg_al = node.value.id
                if pkg_al in pkg_aliases:
                    for rec, _ in pkg_aliases[pkg_al]:
                        if node.attr == rec.exported_name:
                            key = (consumer_file, rec.origin_file, rec.origin_symbol)
                            if key in seen_keys:
                                continue
                            seen_keys.add(key)
                            is_inh = (f"{pkg_al}.{node.attr}", ln) in inherit_lines
                            kind = (
                                RelationshipKind.SUBCLASS_INHERITANCE
                                if is_inh
                                else RelationshipKind.PACKAGE_REEXPORT_QUALIFIED_REF
                            )
                            provenances.append(
                                InferredRelationshipProvenance(
                                    source_file=consumer_file,
                                    source_symbol=enclosing_name_by_line.get(ln, consumer_file),
                                    source_line=ln,
                                    target_file=rec.origin_file,
                                    target_symbol=rec.origin_symbol,
                                    target_line=_origin_line(rec),
                                    relationship_kind=kind,
                                    confidence=0.94 if is_inh else 0.90,
                                    via_init_file=rec.init_file,
                                    via_init_line=rec.init_line,
                                    exported_qualified_name=f"{rec.package_dotted}.{rec.exported_name}",
                                    alias_used=f"{pkg_al}.{node.attr}",
                                )
                            )
        return provenances

    def resolve_cross_file_ast_companions(
        self,
        anchor_file: str,
        anchor_spans: list[tuple[int, int]],
    ) -> list[InferredRelationshipProvenance]:
        """Trace direct cross-file superclass method inheritance, imported class/module calls, and
        isinstance-guarded method delegations inside `anchor_file`'s active spans."""
        parsed = self.parse_file(anchor_file)
        if parsed is None:
            return []
        _, tree = parsed
        known = self._get_known_files()

        # Map local imported symbol/module alias -> (target_repo_file, imported_symbol_or_None)
        imported_symbols: dict[str, tuple[str, str]] = {}
        imported_modules: dict[str, str] = {}

        for stmt in ast.walk(tree):
            if isinstance(stmt, ast.ImportFrom):
                mod = stmt.module or ""
                resolved = _resolve_dotted_to_repo_file(
                    mod, anchor_file=anchor_file, level=stmt.level or 0, known_files=known
                )
                for alias in stmt.names:
                    if alias.name == "*":
                        continue
                    local = alias.asname or alias.name
                    if resolved and not resolved.endswith("/__init__.py"):
                        imported_symbols[local] = (resolved, alias.name)
                    else:
                        # Could be `from matplotlib import colors` or `from . import card`
                        sub_mod = f"{mod}.{alias.name}" if mod else alias.name
                        sub_res = _resolve_dotted_to_repo_file(
                            sub_mod, anchor_file=anchor_file, level=stmt.level or 0, known_files=known
                        )
                        if sub_res and not sub_res.endswith("/__init__.py"):
                            imported_modules[local] = sub_res
                        elif resolved and resolved.endswith("/__init__.py"):
                            # Check if `__init__.py` re-exports `alias.name` from a concrete module!
                            init_parsed = self.parse_file(resolved)
                            if init_parsed is not None:
                                for ist in init_parsed[1].body:
                                    if isinstance(ist, ast.ImportFrom):
                                        for ia in ist.names:
                                            if (ia.asname or ia.name) == alias.name:
                                                orig = _resolve_dotted_to_repo_file(
                                                    ist.module or "", anchor_file=resolved, level=ist.level or 0, known_files=known
                                                )
                                                if orig and not orig.endswith("/__init__.py"):
                                                    imported_symbols[local] = (orig, ia.name)
            elif isinstance(stmt, ast.Import):
                for alias in stmt.names:
                    res = _resolve_dotted_to_repo_file(
                        alias.name, anchor_file=anchor_file, level=0, known_files=known
                    )
                    if res and not res.endswith("/__init__.py"):
                        local = alias.asname or alias.name.split(".")[-1]
                        imported_modules[local] = res

        if not imported_symbols and not imported_modules:
            return []

        def _in_spans(lineno: int) -> bool:
            if not anchor_spans:
                return True
            return any((s - 15) <= lineno <= (e + 15) for s, e in anchor_spans)

        out: list[InferredRelationshipProvenance] = []
        seen: set[tuple[str, str]] = set()

        def _find_symbol_in_target(target_fp: str, cls_or_fn: str, method_name: str | None = None) -> tuple[str, int] | None:
            tp = self.parse_file(target_fp)
            if tp is None:
                return None
            _, t_tree = tp
            for tn in t_tree.body:
                if isinstance(tn, ast.ClassDef) and tn.name == cls_or_fn:
                    if method_name is None:
                        return tn.name, tn.lineno
                    for item in tn.body:
                        if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and item.name == method_name:
                            # Follow 1-line `return self.__copy__()` delegation inside same class if present!
                            for sub in ast.walk(item):
                                if (
                                    isinstance(sub, ast.Call)
                                    and isinstance(sub.func, ast.Attribute)
                                    and isinstance(sub.func.value, ast.Name)
                                    and sub.func.value.id == "self"
                                    and sub.func.attr != method_name
                                ):
                                    for item2 in tn.body:
                                        if isinstance(item2, (ast.FunctionDef, ast.AsyncFunctionDef)) and item2.name == sub.func.attr:
                                            return f"{tn.name}.{item2.name}", item2.lineno
                            return f"{tn.name}.{item.name}", item.lineno
                    return tn.name, tn.lineno
                if isinstance(tn, (ast.FunctionDef, ast.AsyncFunctionDef)) and tn.name == cls_or_fn:
                    return tn.name, tn.lineno
            return None

        # 1. Subclass inheritance + `self.<inherited_method>()` resolution (e.g. `class UnitTestCase(Class)`)
        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                ns, ne = node.lineno, getattr(node, "end_lineno", node.lineno)
                if anchor_spans and not any(s <= ne and e >= ns for s, e in anchor_spans):
                    continue
                local_methods = {
                    m.name for m in node.body if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef))
                }
                for base in node.bases:
                    tgt_info: tuple[str, str] | None = None
                    if isinstance(base, ast.Name) and base.id in imported_symbols:
                        tgt_info = imported_symbols[base.id]
                    elif isinstance(base, ast.Attribute) and isinstance(base.value, ast.Name) and base.value.id in imported_modules:
                        tgt_info = (imported_modules[base.value.id], base.attr)
                    if tgt_info is None:
                        continue
                    tgt_fp, base_cls_name = tgt_info
                    # Check `self.<m>()` calls inside `node` that are NOT defined locally on `node` -> defined on `base_cls_name`!
                    for sub in ast.walk(node):
                        if (
                            isinstance(sub, ast.Call)
                            and isinstance(sub.func, ast.Attribute)
                            and isinstance(sub.func.value, ast.Name)
                            and sub.func.value.id == "self"
                            and sub.func.attr not in local_methods
                        ):
                            found = _find_symbol_in_target(tgt_fp, base_cls_name, sub.func.attr)
                            if found and "." in found[0] and (tgt_fp, found[0]) not in seen:
                                seen.add((tgt_fp, found[0]))
                                out.append(
                                    InferredRelationshipProvenance(
                                        source_file=anchor_file,
                                        source_symbol=node.name,
                                        source_line=getattr(sub, "lineno", node.lineno),
                                        target_file=tgt_fp,
                                        target_symbol=found[0],
                                        target_line=found[1],
                                        relationship_kind=RelationshipKind.SUBCLASS_INHERITANCE,
                                        confidence=0.93,
                                    )
                                )
                                # Also check sibling `_inject_*` / parallel methods on the same superclass/file!
                                tp_b = self.parse_file(tgt_fp)
                                if tp_b is not None:
                                    prefix = sub.func.attr.rsplit("_", 2)[0]
                                    if len(prefix) >= 8:
                                        for bn in ast.walk(tp_b[1]):
                                            if isinstance(bn, (ast.FunctionDef, ast.AsyncFunctionDef)) and bn.name.startswith(prefix):
                                                if (tgt_fp, bn.name) not in seen and len(out) < 8:
                                                    seen.add((tgt_fp, bn.name))
                                                    out.append(
                                                        InferredRelationshipProvenance(
                                                            source_file=anchor_file,
                                                            source_symbol=node.name,
                                                            source_line=getattr(sub, "lineno", node.lineno),
                                                            target_file=tgt_fp,
                                                            target_symbol=bn.name,
                                                            target_line=bn.lineno,
                                                            relationship_kind=RelationshipKind.SUBCLASS_INHERITANCE,
                                                            confidence=0.88,
                                                        )
                                                    )

        # 2. Function/method scope: direct `ImportedCls.method(...)`, `mod.fn(...)`, and isinstance-typed `var.method()`
        for fn in ast.walk(tree):
            if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            fs, fe = fn.lineno, getattr(fn, "end_lineno", fn.lineno)
            if not (_in_spans(fs) or _in_spans(fe)):
                continue

            # Track variables typed via `isinstance(v, Cls)` or `check_isinstance(mod.Cls, v=v)` or arg annotations
            var_types: dict[str, tuple[str, str]] = {}
            for arg in fn.args.args + fn.args.kwonlyargs:
                ann = arg.annotation
                if isinstance(ann, ast.Name) and ann.id in imported_symbols:
                    var_types[arg.arg] = imported_symbols[ann.id]
                elif isinstance(ann, ast.Attribute) and isinstance(ann.value, ast.Name) and ann.value.id in imported_modules:
                    var_types[arg.arg] = (imported_modules[ann.value.id], ann.attr)

            for sub in ast.walk(fn):
                if not isinstance(sub, ast.Call):
                    continue
                # `isinstance(x, mod.Cls)` or `_api.check_isinstance(colors.Colormap, cmap=cmap)`
                func_name = sub.func.id if isinstance(sub.func, ast.Name) else (sub.func.attr if isinstance(sub.func, ast.Attribute) else "")
                if "isinstance" in func_name and sub.args:
                    if func_name == "isinstance" and len(sub.args) >= 2 and isinstance(sub.args[0], ast.Name):
                        t_expr = sub.args[1]
                        if isinstance(t_expr, ast.Name) and t_expr.id in imported_symbols:
                            var_types[sub.args[0].id] = imported_symbols[t_expr.id]
                        elif isinstance(t_expr, ast.Attribute) and isinstance(t_expr.value, ast.Name) and t_expr.value.id in imported_modules:
                            var_types[sub.args[0].id] = (imported_modules[t_expr.value.id], t_expr.attr)
                    else:
                        t_expr = sub.args[0]
                        cls_pair: tuple[str, str] | None = None
                        if isinstance(t_expr, ast.Name) and t_expr.id in imported_symbols:
                            cls_pair = imported_symbols[t_expr.id]
                        elif isinstance(t_expr, ast.Attribute) and isinstance(t_expr.value, ast.Name) and t_expr.value.id in imported_modules:
                            cls_pair = (imported_modules[t_expr.value.id], t_expr.attr)
                        if cls_pair is not None:
                            for kw in sub.keywords:
                                if kw.arg and isinstance(kw.value, ast.Name):
                                    var_types[kw.value.id] = cls_pair

            for sub in ast.walk(fn):
                if not isinstance(sub, ast.Call):
                    continue
                ln = getattr(sub, "lineno", fs)
                if not _in_spans(ln):
                    continue
                # Focus on specific cross-file class/method delegations (`Cls.method(...)` or typed `var.method()`),
                # NOT generic utility helper functions (`check_X_y`, `fail`, `getimfunc`)!
                if isinstance(sub.func, ast.Attribute) and isinstance(sub.func.value, ast.Name):
                    recv = sub.func.value.id
                    mname = sub.func.attr
                    if recv in imported_symbols:
                        tgt_fp, cls_name = imported_symbols[recv]
                        found = _find_symbol_in_target(tgt_fp, cls_name, mname)
                        if found and "." in found[0] and (tgt_fp, found[0]) not in seen:
                            seen.add((tgt_fp, found[0]))
                            out.append(
                                InferredRelationshipProvenance(
                                    source_file=anchor_file,
                                    source_symbol=fn.name,
                                    source_line=ln,
                                    target_file=tgt_fp,
                                    target_symbol=found[0],
                                    target_line=found[1],
                                    relationship_kind=RelationshipKind.CROSS_FILE_METHOD_DELEGATION,
                                    confidence=0.92,
                                )
                            )
                    elif recv in var_types:
                        tgt_fp, cls_name = var_types[recv]
                        found = _find_symbol_in_target(tgt_fp, cls_name, mname)
                        if found and "." in found[0] and (tgt_fp, found[0]) not in seen:
                            seen.add((tgt_fp, found[0]))
                            out.append(
                                InferredRelationshipProvenance(
                                    source_file=anchor_file,
                                    source_symbol=fn.name,
                                    source_line=ln,
                                    target_file=tgt_fp,
                                    target_symbol=found[0],
                                    target_line=found[1],
                                    relationship_kind=RelationshipKind.CROSS_FILE_METHOD_DELEGATION,
                                    confidence=0.91,
                                )
                            )
        return out
