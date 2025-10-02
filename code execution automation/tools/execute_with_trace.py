import json
import traceback
import uuid
import os
import tempfile
from typing import Type, Optional
from pydantic import BaseModel, Field
from langchain.tools import BaseTool

from tools.code_executor import CodeExecutorTool
from tools.tracer import TraceTool, TraceInput
from tools.tracers.cpp_tracer import trace_cpp_code


# ------------------------------
# Input schema for LangChain
# ------------------------------
class ExecuteWithTraceInput(BaseModel):
    code: str = Field(description="The code snippet to execute and trace.")
    execution_result: Optional[dict] = Field(
        default=None,
        description="Optional precomputed execution result."
    )
    input_file: Optional[str] = Field(
        default=None,
        description="Optional input file path for the program."
    )


# ------------------------------
# Utility to save result.json atomically
# ------------------------------
def save_full_execution_result(result: dict, filepath: str) -> None:
    try:
        dirpath = os.path.dirname(filepath) or "."
        os.makedirs(dirpath, exist_ok=True)

        # Step 1: load existing JSON if present
        if os.path.exists(filepath):
            with open(filepath, "r", encoding="utf-8") as f:
                try:
                    data = json.load(f)
                except json.JSONDecodeError:
                    data = []
        else:
            data = []

        # Step 2: append new result
        data.append(result)

        # Step 3: write back atomically
        with tempfile.NamedTemporaryFile("w", delete=False, dir=dirpath, encoding="utf-8") as tmpfile:
            json.dump(data, tmpfile, indent=2)
            tempname = tmpfile.name
        os.replace(tempname, filepath)

    except Exception as e:
        print(f"Failed to write {filepath}: {e}")


# ------------------------------
# ExecuteWithTraceTool
# ------------------------------
class ExecuteWithTraceTool(BaseTool):
    args_schema: Type[BaseModel] = ExecuteWithTraceInput

    def __init__(self):
        super().__init__(
            name="ExecuteWithTrace",
            description=(
                "Executes the provided code snippet and collects its execution trace if supported. "
                "Python tracing is fully supported. C++ execution output is collected, "
                "and function_trace.json is merged if available."
            )
        )

    def _run(
        self,
        code: str,
        execution_result: Optional[dict] = None,
        input_file: Optional[str] = None
    ) -> str:

        combined_result = {
            "task_id": str(uuid.uuid4()),
            "language": "unknown",
            "runtime_image": None,
            "container_id": None,
            "status": "failure",
            "exit_code": -1,
            "stdout": "",
            "stderr": "",
            "start_time": None,
            "end_time": None,
            "duration_seconds": None,
            "trace": [],
            "trace_file": None,
            "workdir": None,
            "logs": {},
            "inputfile": "",
        }

        try:
            # ----------------- Step 1: Execute -----------------
            if execution_result:
                exec_result = execution_result
            else:
                executor_tool = CodeExecutorTool()
                exec_result_str = executor_tool._run(code, input_file=input_file)
                try:
                    exec_result = json.loads(exec_result_str)
                except Exception as e:
                    exec_result = {
                        "task_id": str(uuid.uuid4()),
                        "language": "unknown",
                        "status": "failure",
                        "exit_code": -1,
                        "stdout": exec_result_str or "",
                        "stderr": f"Executor returned invalid JSON: {e}",
                        "workdir": None,
                        "trace": [],
                        "logs": {"executor_error": str(e)},
                        "inputfile": input_file,
                    }

            # ----------------- Step 2: Working directory -----------------
            project_root = "/data1/dineshgu/code execution automation"
            project_temp_dir = os.path.join(project_root, "temp_exec")
            os.makedirs(project_temp_dir, exist_ok=True)
            workdir = exec_result.get("workdir") or tempfile.mkdtemp(prefix="exec_", dir=project_temp_dir)
            combined_result["workdir"] = workdir
            
            # Copy only necessary fields from exec_result
            for key in ("task_id", "language", "status", "exit_code", "stdout", "stderr"):
                combined_result[key] = exec_result.get(key)
            

            language = (combined_result.get("language") or "python").lower()

            # ----------------- Step 3: Trace -----------------
            trace_events = []
            trace_file_path = os.path.join(workdir, "function_trace.json")
            try:
                if language == "python":
                    tracer_tool = TraceTool()
                    tracer_input = TraceInput(code=code, execution_result=exec_result, input_file=input_file)
                    tracer_result_str = tracer_tool._run(tracer_input) or "{}"
                    try:
                        tracer_result = json.loads(tracer_result_str)
                        trace_events = tracer_result.get("trace", [])
                        trace_file_path = tracer_result.get("trace_file", trace_file_path)
                    except Exception as e:
                        trace_events = [{"error": f"Failed to parse tracer output: {e}"}]

                elif language in ("cpp", "c++"):
                    cpp_trace_result = trace_cpp_code(code, exec_result)
                    trace_events = cpp_trace_result.get("trace", [])
                    trace_file_path = cpp_trace_result.get("trace_file", trace_file_path)

            except Exception as e:
                trace_events = [{"error": f"Tracer failed: {str(e)}"}]

            # Save function_trace.json (if not already saved)
            try:
                if trace_events and not os.path.exists(trace_file_path):
                    with open(trace_file_path, "w", encoding="utf-8") as f:
                        json.dump(trace_events, f, indent=2)
            except Exception as e:
                combined_result["logs"]["trace_file_error"] = str(e)

            # ----------------- Step 4: Merge trace -----------------
            combined_result["input_file"] = input_file
            combined_result["trace"] = trace_events
            combined_result["trace_file"] = trace_file_path

            # Include only errors from trace in logs
            trace_errors = [t["error"] for t in trace_events if "error" in t]
            if trace_errors:
                combined_result["logs"]["trace_errors"] = trace_errors

        except Exception as main_e:
            combined_result["exit_code"] = -1
            combined_result["status"] = "failure"
            combined_result["stderr"] = str(main_e)
            combined_result["logs"]["traceback"] = traceback.format_exc()

        finally:
            # ----------------- Step 5: Save result.json -----------------
            os.makedirs(project_root, exist_ok=True)
            result_file_path = os.path.join(project_root, "result.json")
            save_full_execution_result(combined_result, result_file_path)

        return json.dumps(combined_result, indent=2)
