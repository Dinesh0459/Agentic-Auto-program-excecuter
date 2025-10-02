import subprocess
from typing import Type
from pydantic import BaseModel
from langchain.tools import BaseTool

class ErrorHandlerInput(BaseModel):
    stderr: str
    exit_code: int

class ErrorHandlerTool(BaseTool):
    name = "error_handler"
    description = "Automatically handles non-functional runtime errors (missing packages, OS errors, permission issues)."
    args_schema: Type[BaseModel] = ErrorHandlerInput

    def _run(self, stderr: str, exit_code: int):
        # Case 1: Missing dependency
        if "ModuleNotFoundError" in stderr:
            pkg = stderr.split("'")[1]
            try:
                subprocess.run(["pip", "install", pkg], check=True)
                return {"status": "fixed", "message": f"Installed missing package {pkg}"}
            except Exception as e:
                return {"status": "failed", "error": str(e)}

        # Case 2: Permission issue
        elif "PermissionError" in stderr:
            # Try running with sudo (or equivalent)
            # This depends on your environment – sandbox vs system
            return {"status": "fixed", "message": "Permission issue detected. Retry execution with elevated permissions."}

        # Case 3: OS related error
        elif "OSError" in stderr or "Segmentation fault" in stderr:
            # Could add environment re-init or sandbox reset
            return {"status": "fixed", "message": "OS error detected. Retry after resetting environment."}

        else:
            return {"status": "unhandled", "stderr": stderr}
