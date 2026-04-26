# runtime/mcp_clients/google_calendar_client.py
from .base_mcp_client import BaseMCPClient

class GoogleCalendarMCPClient(BaseMCPClient):
    def check_availability(self, start_time: str, end_time: str) -> dict:
        return self.call_tool(
            tool_path="calendar/check_availability",
            method="POST",
            payload={
                "start_time": start_time,
                "end_time": end_time
            }
        )

    def create_event(
        self,
        title: str,
        start_time: str,
        end_time: str,
        location: str = "",
        description: str = ""
    ) -> dict:
        return self.call_tool(
            tool_path="calendar/create_event",
            method="POST",
            payload={
                "title": title,
                "start_time": start_time,
                "end_time": end_time,
                "location": location,
                "description": description
            }
        )