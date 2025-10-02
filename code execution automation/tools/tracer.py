import json
import os
from pydantic import BaseModel, Field
from typing import Optional
from tools.code_executor import CodeExecutorTool
from tools.tracers.python_tracer import trace_python_code  # Python tracer
from tools.tracers.cpp_tracer import trace_cpp_code       # C++ tracer

# ------------------------------
# Input schema for LangChain
# ------------------------------
class TraceInput(BaseModel):
    code: str = Field(description="Code to execute and trace")
    language: Optional[str] = Field(default="python", description="Programming language of the code")
    trace_path: Optional[str] = Field(default=None, description="Optional path to existing trace file")
    execution_result: Optional[dict] = Field(default=None, description="Optional precomputed execution result")
    input_file: Optional[str] = Field(default=None, description="Optional input file path required by the program")

# ------------------------------
# Trace tool
# ------------------------------
class TraceTool:
    name = "TraceTool"
    description = "Returns detailed trace of code execution for Python or C++."
    args_schema: type[BaseModel] = TraceInput

    def _run(self, input: TraceInput) -> str:
        try:
            code = input.code
            lang = (input.language or "python").lower()
            execution_result = input.execution_result or {}
            input_file = input.input_file

            # Ensure execution_result exists
            if not execution_result:
                print("Execution result does not exist")
                executor = CodeExecutorTool()
                raw_result = executor._run(code)
                try:
                    execution_result = json.loads(raw_result)
                except Exception:
                    execution_result = {
                        "stdout": raw_result,
                        "stderr": "",
                        "exit_code": -1,
                        "status": "error",
                    }

            # Determine workdir
            workdir = execution_result.get("workdir") or os.getcwd()
            os.makedirs(workdir, exist_ok=True)

            trace_events = []
            trace_file_path = os.path.join(workdir, "function_trace.json")

            # ----------------- Python tracing -----------------
            if lang == "python":
                trace_data = trace_python_code(code, execution_result, input_file=input_file)
                if isinstance(trace_data, dict):
                    trace_events = trace_data.get("trace", [])
                    program_output = trace_data.get("program_output", "")
                else:
                    trace_events = [str(trace_data)]
                    program_output = execution_result.get("stdout", "")

            # ----------------- C++ tracing -----------------
            elif lang in ("cpp", "c++"):
                trace_data = trace_cpp_code(code, execution_result)
                if isinstance(trace_data, dict):
                    trace_events = trace_data.get("trace", [])
                else:
                    trace_events = [str(trace_data)]
                program_output = execution_result.get("stdout", "")

            else:
                return json.dumps({"error": f"Unsupported language: {lang}"}, indent=2)

            # ----------------- Save trace file -----------------
            try:
                with open(trace_file_path, "w", encoding="utf-8") as f:
                    json.dump(trace_events, f, indent=2)
            except Exception as e:
                execution_result.setdefault("logs", {})["trace_file_error"] = str(e)

            # ----------------- Return JSON payload -----------------
            result_payload = {
                "language": lang,
                "execution_result": execution_result,
                "trace": trace_events,
                "program_output": program_output,
                "trace_file": trace_file_path,
            }

            return json.dumps(result_payload, indent=2)

        except Exception as e:
            return json.dumps({"error": str(e)}, indent=2)
