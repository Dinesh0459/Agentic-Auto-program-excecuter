import os
import uuid
import time
import shutil
import json
import subprocess
import platform
from typing import Dict, Any
import re
import tempfile

# ------------------------------
# Language inference
# ------------------------------
def infer_language(code: str) -> str:
    """Detect Python or C++ using simple heuristics."""
    cpp_patterns = [r'#include\s*<', r'\bint\s+main\s*\(', r'\bcout\s*<<', r'\bcin\s*>>']
    python_patterns = [r'\bdef\b', r'\bimport\b', r'\bprint\s*\(']
    cpp_score = sum(bool(re.search(p, code, re.MULTILINE)) for p in cpp_patterns)
    python_score = sum(bool(re.search(p, code, re.MULTILINE)) for p in python_patterns)
    return "cpp" if cpp_score > python_score else "python"

# ------------------------------
# Run local command safely
# ------------------------------
def _local_run(cmd: list, cwd: str = None, timeout: int = 30, env: dict = None) -> Dict[str, Any]:
    start_time = time.time()
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            cwd=cwd,
            timeout=timeout,
            env=env
        )
        
        return {
            "stdout": proc.stdout,
            "stderr": proc.stderr,
            "exit_code": proc.returncode,
            "start_time": start_time,
            "end_time": time.time(),
            "duration_seconds": round(time.time() - start_time, 3)
        }
    except Exception as e:
        return {
            "stdout": "",
            "stderr": str(e),
            "exit_code": -1,
            "start_time": start_time,
            "end_time": time.time(),
            "duration_seconds": round(time.time() - start_time, 3)
        }

# ------------------------------
# Main executor
# ------------------------------
def run_code(code_str: str, input_file: str = None, language: str = None, timeout: int = 60) -> Dict[str, Any]:
    import os, uuid, tempfile, shutil, platform, time
    from typing import Dict, Any
    # -------------------------
    # Project-based temp folder
    # -------------------------
    project_dir = os.path.abspath(os.path.dirname(__file__))  # your project folder
    base_dir = os.path.join(project_dir, "temp_exec")
    os.makedirs(base_dir, exist_ok=True)
    temp_dir = tempfile.mkdtemp(prefix="exec_", dir=base_dir)

    



    logs = {}
    try:
        # Determine language if not provided
        if not language:
            language = infer_language(code_str)

        # Write code file
        filename = "script.py" if language == "python" else "script.cpp"
        file_path = os.path.join(temp_dir, filename)
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(code_str)

        # Copy input file into temp_dir if provided
        input_in_workdir = input_file  # keep exactly what was passed in
        logs["input_file_in_workdir"] = input_in_workdir

        # Environment setup
        env = os.environ.copy()
        env["PYTHONUNBUFFERED"] = "1"

        # ----------------- Python execution -----------------
        if language == "python":
            cmd = ["python", filename]
            print(input_in_workdir)
            cmd.append(input_in_workdir)
            run_result = _local_run(cmd, cwd=temp_dir, timeout=timeout, env=env)

        # ----------------- C++ execution -----------------
        else:
            exe_name = "script.exe" if platform.system() == "Windows" else "script.out"
            exe_path = os.path.join(temp_dir, exe_name)
            compile_cmd = ["g++", filename, "-o", exe_name]
            compile_result = _local_run(compile_cmd, cwd=temp_dir, timeout=timeout, env=env)
            logs["raw_compile_result"] = compile_result

            if compile_result["exit_code"] != 0:
                return {
                    "task_id": str(uuid.uuid4()),
                    "language": language,
                    "status": "failure",
                    "exit_code": compile_result["exit_code"],
                    "stdout": compile_result["stdout"],
                    "stderr": compile_result["stderr"],
                    "workdir": temp_dir,
                    "trace": [],
                    "trace_file": None,
                    "logs": logs
                }

            cmd = [exe_path]
            if input_in_workdir:
                cmd.append(input_in_workdir)
            run_result = _local_run(cmd, cwd=temp_dir, timeout=timeout, env=env)

        logs["raw_run_result"] = run_result

        return {
            "task_id": str(uuid.uuid4()),
            "language": language,
            "status": "success" if run_result["exit_code"] == 0 else "failure",
            "exit_code": run_result["exit_code"],
            "stdout": run_result.get("stdout", ""),
            "stderr": run_result.get("stderr", ""),
            "start_time": run_result.get("start_time"),
            "end_time": run_result.get("end_time"),
            "duration_seconds": run_result.get("duration_seconds"),
            "workdir": temp_dir,
            "trace": [],
            "trace_file": None,
            "logs": logs
        }

    except Exception as e:
        logs["exception"] = str(e)
        return {
            "task_id": str(uuid.uuid4()),
            "language": language or "unknown",
            "status": "failure",
            "exit_code": -1,
            "stdout": "",
            "stderr": str(e),
            "workdir": temp_dir,
            "trace": [],
            "trace_file": None,
            "logs": logs
        }

