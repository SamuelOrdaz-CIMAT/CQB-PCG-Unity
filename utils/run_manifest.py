"""Manifiestos reproducibles para benchmarks, pilotos y API."""

from __future__ import annotations

import importlib.metadata
import hashlib
import json
import os
import platform
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

from utils.evaluation_contract import (
    AUXILIARY_DIAGNOSTICS,
    CORE_CONTINUOUS_METRICS,
    EVALUATION_CONTRACT_VERSION,
    layout_profile_for_spec,
    quality_profile_for_spec,
)


DEPENDENCIES = ("numpy", "pandas", "matplotlib", "networkx", "shapely", "scipy", "flask")
SOURCE_SUFFIXES = {".py", ".cs"}
EXCLUDED_SOURCE_DIRS = {
    ".git",
    ".mypy_cache",
    ".pytest_cache",
    ".venv",
    "__pycache__",
    "build",
    "dist",
    "env",
    "node_modules",
    "output",
    "outputs",
    "pilot_results",
    "respaldo",
    "sweep_results",
    "tesis",
    "venv",
    "library",
    "temp",
    "obj",
    "logs",
    "builds",
    "usersettings",
    "desktopevidence",
    "verification_local",
}


def _source_fingerprint(root: Path) -> Dict[str, Any]:
    files = []
    aggregate = hashlib.sha256()
    candidates = []
    for current_root, directory_names, file_names in os.walk(root):
        directory_names[:] = sorted(
            name for name in directory_names if name.casefold() not in EXCLUDED_SOURCE_DIRS
        )
        current_path = Path(current_root)
        for name in sorted(file_names):
            path = current_path / name
            if path.suffix.lower() in SOURCE_SUFFIXES or name.startswith("requirements"):
                candidates.append(path)
    for path in candidates:
        relative_path = path.relative_to(root)
        relative = relative_path.as_posix()
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        files.append({"path": relative, "sha256": digest})
        aggregate.update(relative.encode("utf-8"))
        aggregate.update(digest.encode("ascii"))
    return {
        "algorithm": "sha256",
        "identifier": aggregate.hexdigest(),
        "files": files,
    }


def _git_metadata(root: Path) -> Dict[str, Any]:
    try:
        commit = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=root,
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
        dirty = bool(
            subprocess.run(
                ["git", "status", "--porcelain"],
                cwd=root,
                check=True,
                capture_output=True,
                text=True,
            ).stdout.strip()
        )
        tracked = subprocess.run(
            ["git", "ls-files", "--", "."],
            cwd=root,
            check=True,
            capture_output=True,
            text=True,
        ).stdout.splitlines()
        return {
            "available": True,
            "commit": commit,
            "dirty": dirty,
            "source_tracked": bool(tracked),
            "tracked_file_count": len(tracked),
        }
    except Exception as exc:
        return {
            "available": False,
            "commit": None,
            "dirty": None,
            "source_tracked": False,
            "tracked_file_count": 0,
            "error": str(exc),
        }


def build_manifest(
    root: Path,
    command: str,
    spec=None,
    structure_profile: Optional[Dict[str, bool]] = None,
    layout_profile: Optional[Dict[str, bool]] = None,
    quality_profile: Optional[Dict[str, Any]] = None,
    algorithms: Optional[list[str]] = None,
    scales: Optional[list[float]] = None,
    seeds: Optional[list[int]] = None,
    extra: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    versions = {}
    for dependency in DEPENDENCIES:
        try:
            versions[dependency] = importlib.metadata.version(dependency)
        except importlib.metadata.PackageNotFoundError:
            versions[dependency] = None
    source_fingerprint = _source_fingerprint(root)
    project_state = _git_metadata(root)
    version_identifier = (
        project_state.get("commit")
        if project_state.get("available") and not project_state.get("dirty")
        else source_fingerprint["identifier"]
    )
    resolved_layout_profile = (
        layout_profile
        if layout_profile is not None
        else structure_profile
        if structure_profile is not None
        else layout_profile_for_spec(spec)
        if spec is not None
        else None
    )
    return {
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "evaluation_contract_version": EVALUATION_CONTRACT_VERSION,
        "version_identifier": version_identifier,
        "command": command,
        "python": sys.version,
        "platform": platform.platform(),
        "dependencies": versions,
        "project_state": project_state,
        "source_fingerprint": source_fingerprint,
        "configuration": spec.to_dict() if spec is not None else None,
        "layout_profile": resolved_layout_profile,
        "structure_profile": resolved_layout_profile,
        "quality_profile": (
            quality_profile
            if quality_profile is not None
            else quality_profile_for_spec(spec) if spec is not None else None
        ),
        "quality_profile_role": "exploratory_calibrated_profile",
        "core_continuous_metrics": list(CORE_CONTINUOUS_METRICS),
        "auxiliary_diagnostics": list(AUXILIARY_DIAGNOSTICS),
        "algorithms": list(algorithms or []),
        "scales": list(scales or []),
        "seeds": list(seeds or []),
        "extra": extra or {},
    }


def write_manifest(path: Path, manifest: Dict[str, Any]) -> None:
    path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
