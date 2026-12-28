# -*- coding: utf-8 -*-
"""
L1 聯邦倉儲差異比對模組 (engine/ops/sync.py)
從 engine/compiler.py 抽離，零 ANSI、零 UI，回傳結構化 dict（可直接序列化為 JSON）。
"""

import os
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional


def _collect_tree_files(directory: Path) -> Dict[str, Path]:
    files_map: Dict[str, Path] = {}
    for root, dirs, files in os.walk(directory):
        dirs[:] = [d for d in dirs if d not in {".git", "__pycache__", ".DS_Store"}]
        for f in files:
            if f.endswith((".pyc", ".tmp")):
                continue
            p = Path(root) / f
            files_map[str(p.relative_to(directory))] = p
    return files_map


def compute_federation_diff(base_dir: Path, prefix1: str, prefix2: str) -> Dict[str, Any]:
    """
    全量比對兩組聯邦倉儲群 (如 openlab-* vs homelab-*) 的檔案結構與內容差異。
    回傳純資料 dict（零 ANSI / 零 print）。
    """
    repo_archetypes = ["operations", "configs", "secrets"]
    for legacy_arch in ["ansible", "tools", "workflows"]:
        if (base_dir / f"{prefix1}{legacy_arch}").exists() or (base_dir / f"{prefix2}{legacy_arch}").exists():
            if legacy_arch not in repo_archetypes:
                repo_archetypes.append(legacy_arch)

    components: List[Dict[str, Any]] = []
    total_identical = 0
    total_diff = 0
    total_new = 0
    total_missing = 0

    for arch in repo_archetypes:
        dir1 = base_dir / f"{prefix1}{arch}"
        dir2 = base_dir / f"{prefix2}{arch}"
        comp: Dict[str, Any] = {
            "archetype": arch,
            "dir1": dir1.name,
            "dir2": dir2.name,
            "dir1_exists": dir1.exists(),
            "dir2_exists": dir2.exists(),
            "new_in_first": [],
            "only_in_second": [],
            "modified": [],
            "errors": [],
            "identical_count": 0,
            "parity": False,
        }
        if not dir1.exists() or not dir2.exists():
            components.append(comp)
            continue

        files1 = _collect_tree_files(dir1)
        files2 = _collect_tree_files(dir2)
        all_rel = sorted(set(files1.keys()) | set(files2.keys()))

        for rel in all_rel:
            f1 = files1.get(rel)
            f2 = files2.get(rel)
            if f1 and not f2:
                comp["new_in_first"].append(rel)
                total_new += 1
            elif f2 and not f1:
                comp["only_in_second"].append(rel)
                total_missing += 1
            else:
                assert f1 is not None and f2 is not None
                try:
                    if f1.read_bytes() == f2.read_bytes():
                        comp["identical_count"] += 1
                        total_identical += 1
                    else:
                        comp["modified"].append(rel)
                        total_diff += 1
                except Exception as e:
                    comp["errors"].append({"path": rel, "error": str(e)})

        comp["parity"] = not (comp["new_in_first"] or comp["only_in_second"] or comp["modified"] or comp["errors"])
        components.append(comp)

    return {
        "base_dir": str(base_dir),
        "prefix1": prefix1,
        "prefix2": prefix2,
        "components": components,
        "summary": {
            "identical": total_identical,
            "modified": total_diff,
            "new_in_first": total_new,
            "only_in_second": total_missing,
        },
    }


def sync_directory_tree(
    src: Path,
    dst: Path,
    apply: bool,
    exclude_names=None,
    delete_stale: bool = False,
    transform_text_fn: Optional[Callable[[str, str], str]] = None,
    rename_fn: Optional[Callable[[str, str], Optional[str]]] = None,
    allowlist_fn: Optional[Callable[[str], bool]] = None,
    preserve_prefixes=None,
    on_event: Optional[Callable[[str, str], None]] = None,
) -> int:
    """
    遞迴同步目錄樹（純 L1，零 ANSI）。
    on_event(event_kind, rel_path)：event_kind ∈ {'copied', 'diff', 'removed_excluded', 'removed_stale'}
    """
    if exclude_names is None:
        exclude_names = set()
    if preserve_prefixes is None:
        preserve_prefixes = set()
    default_ignores = {"__pycache__", ".git", ".DS_Store"}

    total_synced = 0
    expected_dst_files = set()
    if not src.exists():
        return total_synced

    def _emit(kind: str, rel: str) -> None:
        if on_event:
            on_event(kind, rel)

    def is_excluded(rel_str: str, base_name: str) -> bool:
        if base_name in default_ignores or base_name in exclude_names:
            return True
        if rel_str in exclude_names:
            return True
        for ex in exclude_names:
            if ex.endswith("/") and rel_str.startswith(ex):
                return True
            if "/" in ex and (rel_str == ex or rel_str.startswith(ex + "/")):
                return True
        return False

    for root, dirs, files in os.walk(src):
        rel_root = Path(root).relative_to(src)
        dirs[:] = [
            d for d in dirs
            if not is_excluded(str((rel_root / d).as_posix()) if rel_root != Path(".") else d, d)
        ]

        for f in files:
            rel_file = rel_root / f if rel_root != Path(".") else Path(f)
            rel_file_str = str(rel_file.as_posix())
            if is_excluded(rel_file_str, f):
                continue
            if allowlist_fn and not allowlist_fn(rel_file_str):
                continue
            if any(f.endswith(ext) for ext in (".pyc", ".pyo", ".tmp")):
                continue

            src_file = Path(root) / f
            dest_name = f
            if rename_fn:
                dest_name = rename_fn(rel_file_str, f)
                if dest_name is None:
                    continue

            target_file_rel = rel_root / dest_name if rel_root != Path(".") else Path(dest_name)
            expected_dst_files.add(str(target_file_rel.as_posix()))
            dst_file = dst / target_file_rel

            if transform_text_fn:
                ext = src_file.suffix.lower()
                binary_exts = {".png", ".jpg", ".jpeg", ".gif", ".ico", ".pdf", ".zip", ".tar", ".gz", ".pyc", ".bin"}
                if ext not in binary_exts:
                    try:
                        text = src_file.read_text(encoding="utf-8")
                        transformed = transform_text_fn(text, str(target_file_rel.as_posix()))
                        new_bytes = transformed.encode("utf-8")
                    except UnicodeDecodeError:
                        new_bytes = src_file.read_bytes()
                else:
                    new_bytes = src_file.read_bytes()
            else:
                new_bytes = src_file.read_bytes()

            is_diff = True
            if dst_file.exists():
                try:
                    if dst_file.read_bytes() == new_bytes:
                        is_diff = False
                except Exception:
                    is_diff = True

            if is_diff:
                total_synced += 1
                if apply:
                    dst_file.parent.mkdir(parents=True, exist_ok=True)
                    dst_file.write_bytes(new_bytes)
                    try:
                        if os.access(src_file, os.X_OK):
                            dst_file.chmod(src_file.stat().st_mode)
                    except Exception:
                        pass
                    _emit("copied", str(target_file_rel))
                else:
                    _emit("diff", str(target_file_rel))

    if apply and delete_stale and dst.exists():
        def _is_preserved(rel_f: str) -> bool:
            for pref in preserve_prefixes:
                if pref.endswith("/") and rel_f.startswith(pref):
                    return True
                if rel_f == pref or rel_f.startswith(pref + "/"):
                    return True
            return False

        for root, _dirs, files in os.walk(dst, topdown=False):
            rel_path = Path(root).relative_to(dst)
            for f in files:
                rel_f_str = str((rel_path / f).as_posix()) if rel_path != Path(".") else f
                if _is_preserved(rel_f_str):
                    continue
                if (allowlist_fn and not allowlist_fn(rel_f_str)) or is_excluded(rel_f_str, f) or any(f.endswith(ext) for ext in (".pyc", ".pyo")):
                    (Path(root) / f).unlink(missing_ok=True)
                    _emit("removed_excluded", rel_f_str)
                    continue
                if rel_f_str not in expected_dst_files:
                    (Path(root) / f).unlink(missing_ok=True)
                    _emit("removed_stale", rel_f_str)
            if Path(root) != dst and not os.listdir(root):
                try:
                    os.rmdir(root)
                except Exception:
                    pass

    return total_synced
