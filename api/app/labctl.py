import os
import subprocess
from dataclasses import dataclass
from .settings import settings

@dataclass
class LabResult:
    ok: bool
    stdout: str
    stderr: str
    rc: int

def _run(cmd: list[str], cwd: str) -> LabResult:
    p = subprocess.run(
        cmd,
        cwd=cwd,
        text=True,
        capture_output=True,
        env=os.environ.copy(),
    )
    return LabResult(ok=(p.returncode == 0), stdout=p.stdout, stderr=p.stderr, rc=p.returncode)

def cmd_create(lab_yaml: str, run_id: str) -> LabResult:
    return _run(
        ["python", f"{settings.LABCTL_PATH}/labctl.py", "create", "--run-id", run_id, lab_yaml],
        cwd=settings.LABCTL_PATH,
    )

def cmd_destroy(lab_yaml: str) -> LabResult:
    return _run(
        ["python", f"{settings.LABCTL_PATH}/labctl.py", "destroy", lab_yaml],
        cwd=settings.LABCTL_PATH,
    )
