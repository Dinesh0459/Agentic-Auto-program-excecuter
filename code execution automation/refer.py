# test_agent_flow.py
from agent import Agent
from gpt_oss_llm import GPTOSSLLM
from tools.execute_with_trace import ExecuteWithTraceTool
from pathlib import Path
import shutil
import tempfile

def read_program_file(file_path="program.py"):
    program_file = Path(file_path)
    if not program_file.exists():
        print("file not found")
        raise FileNotFoundError(f"{program_file} not found")
    return program_file.read_text(encoding="utf-8")

def read_optional_input():
    """
    Returns the path to the input file if it exists.
    Prioritizes input.txt over input.yaml.
    """
    input_txt = Path("input.txt")
    input_yaml = Path("input.yaml")

    if input_txt.exists():
        return str(input_txt.resolve())
    elif input_yaml.exists():
        return str(input_yaml.resolve())
    else:
        return None

def main():
    # 1️⃣ Read program
    python_program = read_program_file()

    # 2️⃣ Read optional input and ensure valid path
    program_input = read_optional_input()

    if program_input is None:
        # Create a safe default input.yaml
        default_input = Path("input.yaml")
        if not default_input.exists():
            default_input.write_text("students: []\n", encoding="utf-8")
        program_input = str(default_input.resolve())

    else:
        # Ensure absolute path and copy to temp exec folder for safe access
        program_input_path = Path(program_input).resolve()
        temp_exec_dir = Path(tempfile.mkdtemp(prefix="exec_"))
        temp_input_path = temp_exec_dir / program_input_path.name
        shutil.copy(program_input_path, temp_input_path)
        program_input = str(temp_input_path.resolve())

    # 3️⃣ Initialize LLM and Agent
    llm = GPTOSSLLM(local_server_url="http://127.0.0.1:8000/models/GPT-OSS-20B")
    agent = Agent(llm=llm, tools=[ExecuteWithTraceTool()])

    # 4️⃣ Run program via agent
    agent.run(python_program, program_input=program_input)

if __name__ == "__main__":
    main()
