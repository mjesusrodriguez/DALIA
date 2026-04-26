# runtime/agents/calendar_agent.py
from .base_agent import BaseAgent
from runtime.mcp_clients.google_calendar_client import GoogleCalendarMCPClient


class CalendarAgent(BaseAgent):
    def __init__(self, base_url: str):
        super().__init__(
            agent_id="CalendarAgent",
            executable_capabilities=[
                "calendar.check_availability",
                "calendar.create_event"
            ]
        )
        self.client = GoogleCalendarMCPClient(base_url=base_url)

    def execute(self, capability_id: str, params: dict) -> dict:
        if not self.can_execute(capability_id):
            raise ValueError(f"{self.agent_id} cannot execute {capability_id}")

        if capability_id == "calendar.check_availability":
            return self.client.check_availability(
                start_time=params["start_time"],
                end_time=params["end_time"]
            )

        if capability_id == "calendar.create_event":
            return self.client.create_event(
                title=params["title"],
                start_time=params["start_time"],
                end_time=params["end_time"],
                location=params.get("location", ""),
                description=params.get("description", "")
            )

        raise ValueError(f"Unsupported capability: {capability_id}")