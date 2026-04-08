from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path


def resolve_dbt_executable(project_dir: str | Path) -> str:
    project_dir = Path(project_dir).resolve()
    configured = os.environ.get("MOMI_DBT_EXECUTABLE")
    if configured and Path(configured).exists():
        return configured

    local_venv_dbt = project_dir / ".venv" / "bin" / "dbt"
    if local_venv_dbt.exists():
        return str(local_venv_dbt)

    from_path = shutil.which("dbt")
    if from_path:
        return from_path

    if configured:
        raise FileNotFoundError(
            f"Configured MOMI_DBT_EXECUTABLE was not found: {configured}. "
            f"Install dbt in .venv or set MOMI_DBT_EXECUTABLE to a valid path."
        )

    raise FileNotFoundError(
        "dbt executable not found. Install dbt in .venv or set MOMI_DBT_EXECUTABLE."
    )


def run_dbt_build(
    project_dir: str | Path,
    profiles_dir: str | Path,
    db_path: str | Path,
) -> subprocess.CompletedProcess[str]:
    project_dir = Path(project_dir).resolve()
    env = os.environ.copy()
    env["DBT_PROFILES_DIR"] = str(Path(profiles_dir).resolve())
    env["MOMI_DUCKDB_PATH"] = str(Path(db_path).resolve())
    env.setdefault("HOME", str(project_dir))
    env.setdefault("DUCKDB_EXTENSION_DIRECTORY", str((project_dir / ".duckdb_extensions").resolve()))
    dbt_executable = resolve_dbt_executable(project_dir)
    result = subprocess.run(
        [dbt_executable, "build", "--project-dir", str(project_dir)],
        text=True,
        capture_output=True,
        env=env,
    )
    if result.returncode != 0:
        raise RuntimeError(
            "dbt build failed.\n\n"
            f"stdout:\n{result.stdout}\n\n"
            f"stderr:\n{result.stderr}"
        )
    return result
