import asyncio
import json
from typing import Dict, Any

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


class HotelMCPClient(object):
    def __init__(self, server_url: str = "http://127.0.0.1:8001/mcp") -> None:
        self.server_url = server_url

    async def _call_tool_async(self, tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        async with streamable_http_client(self.server_url) as (read_stream, write_stream, _):
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()
                result = await session.call_tool(tool_name, arguments=arguments)

                if getattr(result, "structuredContent", None) is not None:
                    return result.structuredContent

                if getattr(result, "content", None):
                    content0 = result.content[0]
                    if hasattr(content0, "text"):
                        try:
                            return json.loads(content0.text)
                        except Exception:
                            return {"text": content0.text}

                return {"result": str(result)}

    def call_tool(self, tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        return asyncio.run(self._call_tool_async(tool_name, arguments))

    def find_hotels(self, arguments: Dict[str, Any]) -> Dict[str, Any]:
        return self.call_tool("find_hotels", arguments)

    def book_hotel_room(self, arguments: Dict[str, Any]) -> Dict[str, Any]:
        return self.call_tool("book_hotel_room", arguments)