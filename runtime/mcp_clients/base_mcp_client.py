# runtime/mcp_clients/base_mcp_client.py
import requests


class BaseMCPClient:
    def __init__(self, base_url: str):
        self.base_url = base_url.rstrip("/")

    def call_tool(self, tool_path: str, method: str = "POST", payload: dict | None = None) -> dict:
        url = f"{self.base_url}/{tool_path.lstrip('/')}"
        payload = payload or {}

        if method.upper() == "GET":
            response = requests.get(url, params=payload, timeout=30)
        else:
            response = requests.post(url, json=payload, timeout=30)

        response.raise_for_status()

        try:
            return response.json()
        except Exception:
            return {"raw_text": response.text}