import sys
import io
import tempfile
import os
from contextlib import redirect_stdout

def trace_python_code(code: str, execution_result: dict, input_file: str = None):
    trace_lines = []
    stdout_buffer = io.StringIO()
    program_filename = "<user_code>"

    def tracer(frame, event, arg):
        if event == "line":
            # Only include lines from our actual program
            if frame.f_code.co_filename == program_filename:
                trace_lines.append(frame.f_lineno)
        return tracer

    globals_dict = {"__name__": "__main__"}

    # Backup sys.argv
    sys_argv_backup = sys.argv[:]
    if input_file:
        sys.argv = ["program.py", input_file]

    sys.settrace(tracer)

    try:
        with redirect_stdout(stdout_buffer):
            # Compile code with filename so tracer can filter
            exec(compile(code, program_filename, "exec"), globals_dict)
    except SystemExit as e:
        stdout_buffer.write(f"\n[Program exited with code {e.code}]\n")
    finally:
        sys.settrace(None)
        sys.argv = sys_argv_backup

    simplified_trace = compress_trace(trace_lines)

    trace_file_fd, trace_file_path = tempfile.mkstemp(suffix="_trace.txt", text=True)
    with os.fdopen(trace_file_fd, "w") as f:
        f.write("\n".join(map(str, trace_lines)))

    return {
        "trace": simplified_trace,
        "program_output": stdout_buffer.getvalue().strip(),
        "execution_result": execution_result,
        "trace_file": trace_file_path
    }

def compress_trace(trace_lines):
    if not trace_lines:
        return ""

    result = []
    i = 0
    while i < len(trace_lines):
        line = trace_lines[i]
        if i + 1 < len(trace_lines) and trace_lines[i + 1] == line:
            result.append(f"{{{line}}}^n")
            while i + 1 < len(trace_lines) and trace_lines[i + 1] == line:
                i += 1
        else:
            result.append(str(line))
        if i < len(trace_lines) - 1:
            result.append("->")
        i += 1

    return "".join(result)
