import os
import requests
from langchain.llms.base import LLM
from typing import Optional, Any, Mapping, List
from dotenv import load_dotenv

# Load environment variables from .env if present
load_dotenv()

class ClaudeSonnetLLM(LLM):
    """Custom LangChain LLM for Anthropic's Claude Sonnet 4.5."""

    api_key: Optional[str] = None
    model: str = "claude-sonnet-4-5-20250929"

    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None, **kwargs: Any):
        super().__init__(**kwargs)
        # Load from parameter or environment variable
        self.api_key = api_key or os.getenv("ANTHROPIC_API_KEY")
        if not self.api_key:
            raise ValueError(
                "Claude API Key not found. Provide api_key or set ANTHROPIC_API_KEY in environment."
            )
        if model:
            self.model = model

    def _call(self, prompt: str, stop: Optional[List[str]] = None) -> str:
        url = "https://api.anthropic.com/v1/messages"
        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
            "Content-Type": "application/json",
        }
        json_data = {
            "model": self.model,
            "max_tokens": 1024,
            "messages": [{"role": "user", "content": prompt}],
        }
        if stop:
            json_data["stop_sequences"] = stop

        try:
            response = requests.post(url, headers=headers, json=json_data)
            response.raise_for_status()
            data = response.json()
            if "content" in data and len(data["content"]) > 0:
                return data["content"][0].get("text", "")
            return "No response text found from Claude API."
        except requests.exceptions.RequestException as e:
            return f"API Request failed: {e}"
        except (KeyError, IndexError) as e:
            return f"Error parsing response from API: {e}. Response: {response.text}"

    @property
    def _identifying_params(self) -> Mapping[str, Any]:
        return {"api_key": self.api_key, "model": self.model}

    @property
    def _llm_type(self) -> str:
        return "claude_sonnet"
