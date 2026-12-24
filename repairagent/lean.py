"""Compile Lean code with `lake env lean` inside a Mathlib project."""
from __future__ import annotations

import os
import re
import subprocess
import uuid
from dataclasses import dataclass
from pathlib import Path

# Model output is untrusted and Lean can run arbitrary code while it elaborates.
FORBIDDEN = re.compile(
    r"#eval|#print\s+axioms|run_cmd|run_elab|run_meta|\belab\b|\bmacro\b|\bsyntax\b|"
    r"\binitialize\b|\bunsafe\b|\bextern\b|IO\.|\bimport\b|open\s+Lean|"
    r"\bimplemented_by\b|\bopaque\b|\baxiom\b|\bset_option\b",
)


@dataclass
class CompileResult:
    ok: bool
    sorry: bool
    output: str
    timed_out: bool = False
    refused: bool = False

    @property
    def proved(self) -> bool:
        return self.ok and not self.sorry


def clean_env() -> dict:
    """Lean runs model-written code: do not hand it our API keys."""
    return {k: v for k, v in os.environ.items() if not k.upper().endswith("_KEY")}


def strip_comments(code: str) -> str:
    code = re.sub(r"/-.*?-/", "", code, flags=re.S)
    return re.sub(r"--[^\n]*", "", code)


def is_safe(code: str) -> bool:
    return FORBIDDEN.search(strip_comments(code)) is None


def compile_lean(source: str, project_dir: str | Path, timeout: int = 180) -> CompileResult:
    """Compile a complete Lean file. Safety checks belong to the caller (see `is_safe`)."""
    project_dir = Path(project_dir)
    tmp = project_dir / ".repair_tmp"
    tmp.mkdir(exist_ok=True)
    path = tmp / f"{uuid.uuid4().hex}.lean"
    path.write_text(source, encoding="utf-8")
    try:
        proc = subprocess.run(
            ["lake", "env", "lean", str(path)],
            cwd=project_dir,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            env=clean_env(),
        )
    except subprocess.TimeoutExpired:
        return CompileResult(False, False, f"timeout after {timeout}s", timed_out=True)
    finally:
        path.unlink(missing_ok=True)
    output = (proc.stdout + proc.stderr).strip()
    sorry = "declaration uses 'sorry'" in output or re.search(r"\bsorry\b", strip_comments(source)) is not None
    return CompileResult(proc.returncode == 0, sorry, output)
