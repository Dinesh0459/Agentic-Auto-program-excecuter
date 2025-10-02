import json
import re
import uuid
import tempfile
import shutil
import os
from langchain.tools import BaseTool
from typing import Type, Optional
from pydantic import BaseModel, Field
from executor import run_code  # Your actual code execution function


# -----------------------
# Input schema
# -----------------------
class CodeExecutorInput(BaseModel):
    code: str = Field(description="The code snippet to execute.")
    input_file: Optional[str] = Field(
        default=None,
        description="Optional input file path for the program."
    )


# -----------------------
# CodeExecutorTool
# -----------------------
class CodeExecutorTool(BaseTool):
    name: str = "CodeExecutor"
    description: str = (
        "Executes the provided code snippet. "
        "Automatically detects the programming language and returns execution details. "
        "Supports optional input file for programs that read from disk."
    )
    args_schema: Type[BaseModel] = CodeExecutorInput

    @staticmethod
    def infer_language(code: str) -> str:
        """
        Simple heuristic to detect Python or C++.
        Defaults to 'python' if uncertain.
        """
        code = (code or "").strip()
        cpp_patterns = [r'#include\s*<', r'\bint\s+main\s*\(', r'\bcout\s*<<', r'\bcin\s*>>', r'\bclass\s+\w+\s*{']
        python_patterns = [r'^\s*#', r'\bdef\b', r'\bimport\b', r'\bprint\s*\(', r'\bclass\b', r':\s*(#.*)?$']
        cpp_score = sum(bool(re.search(p, code, re.MULTILINE)) for p in cpp_patterns)
        python_score = sum(bool(re.search(p, code, re.MULTILINE)) for p in python_patterns)
        return "cpp" if cpp_score > python_score else "python"

    def _run(self, code: str, input_file: Optional[str] = None) -> str:
        """
        Execute code with optional input file.
        Returns JSON string containing execution metadata.
        """
        result = {
            "task_id": str(uuid.uuid4()),
            "language": "unknown",
            "stdout": "",
            "stderr": "",
            "exit_code": -1,
            "status": "failure",
            "workdir": None,
            "trace": [],
            "logs": {},
            "runtime_image": None,
            "trace_path": None,
            "container_id": None,
        }

        workdir = tempfile.mkdtemp(prefix="exec_")
        result["workdir"] = workdir
        logs = result["logs"]

        old_cwd = os.getcwd()
        try:
            # ----------------- Prepare input file -----------------
            input_in_workdir = input_file  # keep exactly what was passed in
            logs["input_file_in_workdir"] = input_in_workdir

            os.chdir(workdir)

            # ----------------- Determine language -----------------
            language = self.infer_language(code)
            result["language"] = language

            # ----------------- Execute code -----------------

            try:
                raw_ret = run_code(language=language, code_str=code, input_file=input_in_workdir)
            except Exception as exec_exc:
                import traceback as _tb
                tb = _tb.format_exc()
                result.update({
                    "stdout": "",
                    "stderr": f"run_code raised exception: {exec_exc}\n{tb}",
                    "exit_code": -1,
                    "status": "error",
                })
                logs["raw_exception"] = str(exec_exc)
                logs["raw_traceback"] = tb
                logs["raw_result"] = None
                return json.dumps(result)

            logs["raw_result"] = raw_ret

            # ----------------- Normalize result -----------------
            if isinstance(raw_ret, dict):
                exec_result = raw_ret
            else:
                try:
                    exec_result = json.loads(raw_ret) if isinstance(raw_ret, str) else {"stdout": str(raw_ret)}
                except Exception:
                    exec_result = {"stdout": str(raw_ret)}

            # Merge keys
            result.update({
                "stdout": exec_result.get("stdout", result["stdout"]),
                "stderr": exec_result.get("stderr", result["stderr"]),
                "exit_code": int(exec_result.get("exit_code", result["exit_code"])),
                "status": exec_result.get("status", "success" if exec_result.get("exit_code", 0) == 0 else "failure"),
                "language": exec_result.get("language", result["language"]),
                "runtime_image": exec_result.get("runtime_image", result.get("runtime_image")),
                "trace_path": exec_result.get("trace_path", result.get("trace_path")),
                "workdir": os.path.normpath(exec_result.get("workdir", workdir)),
            })

            exec_logs = exec_result.get("logs", {})
            if isinstance(exec_logs, dict):
                logs.update(exec_logs)
            logs.setdefault("raw_result", raw_ret)

            # ----------------- Load function_trace.json if exists -----------------
            trace_file = os.path.join(result["workdir"], "function_trace.json")
            if os.path.exists(trace_file):
                try:
                    with open(trace_file, "r", encoding="utf-8") as f:
                        trace_data = json.load(f)
                        result["trace"] = trace_data.get("trace", [])
                        result["trace_path"] = trace_file
                except Exception as e:
                    logs["trace_load_error"] = str(e)

            return json.dumps(result, indent=2)

        except Exception as top_e:
            import traceback as _tb
            tb = _tb.format_exc()
            result.update({
                "stdout": result.get("stdout", ""),
                "stderr": f"Executor internal error: {top_e}\n{tb}",
                "exit_code": -1,
                "status": "error",
            })
            logs["executor_internal_traceback"] = tb
            return json.dumps(result, indent=2)

        finally:
            try:
                os.chdir(old_cwd)
            except Exception:
                pass

    async def _arun(self, code: str, input_file: Optional[str] = None) -> str:
        raise NotImplementedError("Async execution not implemented")
