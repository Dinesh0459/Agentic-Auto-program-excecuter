import json
from pathlib import Path
from agent import create_agent

def read_program_file(file_path):  
    program_file = Path(file_path)
    if not program_file.exists():
        raise FileNotFoundError(f"{program_file} not found")
    return program_file.read_text(encoding="utf-8")

def read_optional_input(json_file):
    json_path = Path(json_file).resolve()
    with open(json_path, "r", encoding="utf-8") as f:   
        data = json.load(f)

    input_paths = []
    base_dir = json_path.parent
    for test in data.get("sec_tests", []):
        input_file = test.get("input", "").strip()
        if input_file:
            input_paths.append(str(base_dir / input_file))
    return input_paths

def main(program_file, json_file):
    

    # 2️⃣ Read program + inputs
    python_program = read_program_file(program_file)
    program_inputs = read_optional_input(json_file)

    # 3️⃣ Create the LangChain-style agent
    agent = create_agent()

    # 4️⃣ Construct the robust self-healing prompt
    for inp in program_inputs:
        prompt = f"""You are a smart, self-healing code execution engine. For every code snippet:

1. Always call the ExecuteWithTraceTool first as we are executing the program.
2. Whenever there is some execution error while exectuing the program due to the setup invoke ErrorHandlerTool 
3. Return the tool’s JSON output (success or final failure).

Program:
{python_program}

Input file: {inp}
"""
        response = agent.invoke({"input": prompt})
        print("=== Agent Response ===")
        print(response)

if __name__ == "__main__":
    import sys
    if len(sys.argv) != 3:
        print("Usage: python test_agent_flow.py <program.py> <config.json>")
        sys.exit(1)

    program_file, json_file = sys.argv[1], sys.argv[2]
    main(program_file, json_file)
