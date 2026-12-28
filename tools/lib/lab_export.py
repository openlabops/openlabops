# -*- coding: utf-8 -*-
"""
OpenLabOps Unified Config Export Tool (tools/lib/lab_export.py)
Push / Pull 共用同一套白名單匯出邏輯；零外部相依（100% Python 標準庫）。
預設只將白名單檔案寫入目標目錄，不自動強制 push。
"""

import argparse
import json
import shutil
import sys
from pathlib import Path
from typing import Dict, List, Optional

from core.export_core import (
    EXPORT_PROFILES,
    is_export_path_excluded,
    resolve_profile_allowlist,
    summarize_export_plan,
)


def plan_profile_export(
    profile: str,
    home_dir: Optional[Path] = None,
) -> List[Dict[str, str]]:
    """掃描來源家目錄，產生結構化匯出計畫（零寫入）。"""
    home = home_dir or Path.home()
    entries: List[Dict[str, str]] = []
    for rel in resolve_profile_allowlist(profile):
        src = home / rel
        if is_export_path_excluded(rel):
            entries.append({"path": rel, "action": "exclude", "reason": "excluded_pattern"})
        elif src.exists():
            entries.append({"path": rel, "action": "copy", "reason": "present"})
        else:
            entries.append({"path": rel, "action": "skip", "reason": "missing"})
    return entries


def run_export(
    profile: str,
    target_dir: Path,
    home_dir: Optional[Path] = None,
    dry_run: bool = False,
) -> Dict[str, object]:
    """依白名單執行匯出（dry_run=True 時零寫入）。"""
    home = home_dir or Path.home()
    entries = plan_profile_export(profile, home_dir=home)
    if not dry_run:
        target_dir.mkdir(parents=True, exist_ok=True)
        for item in entries:
            if item["action"] != "copy":
                continue
            rel = item["path"]
            src = home / rel
            dst = target_dir / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            if src.is_dir():
                def _ignore_excluded(dirpath: str, names: List[str]) -> List[str]:
                    ignored: List[str] = []
                    base_d = Path(dirpath)
                    for nm in names:
                        child = base_d / nm
                        try:
                            child_rel = str(child.relative_to(home))
                        except ValueError:
                            child_rel = nm
                        if child.is_symlink() or is_export_path_excluded(child_rel):
                            ignored.append(nm)
                    return ignored

                shutil.copytree(src, dst, symlinks=True, ignore=_ignore_excluded, dirs_exist_ok=True)
            elif not src.is_symlink():
                shutil.copy2(src, dst)
    return {
        "ok": True,
        "profile": profile,
        "target_dir": str(target_dir),
        "dry_run": dry_run,
        "summary": summarize_export_plan(entries),
        "entries": entries,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="lab-export", description="Unified Push/Pull config export tool")
    parser.add_argument("--profile", choices=sorted(EXPORT_PROFILES.keys()), default="kde")
    parser.add_argument("--target-dir", required=True, help="Destination directory for exported configs")
    parser.add_argument("--home-dir", default=None, help="Override source home directory (default: $HOME)")
    parser.add_argument("--dry-run", action="store_true", help="Plan export without copying files")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    res = run_export(
        profile=args.profile,
        target_dir=Path(args.target_dir),
        home_dir=Path(args.home_dir) if args.home_dir else None,
        dry_run=args.dry_run,
    )
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        s = res["summary"]
        mode = "DRY-RUN" if res["dry_run"] else "EXPORTED"
        print(f"[{mode}] profile={res['profile']} target={res['target_dir']} copy={s['copy_count']} skip={s['skip_count']}")
    return 0 if res.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
