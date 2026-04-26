from typing import Dict, Any, List

from .base_agent import BaseAgent
from ..mcp_clients.attraction_mcp_client import AttractionMCPClient


class AttractionAgent(BaseAgent):
    def __init__(self) -> None:
        super().__init__(
            agent_id="AttractionAgent",
            executable_capabilities=[
                "attractions.book_museum_tickets",
                "attractions.book_boat_tour",
                "attractions.book_free_tour",
            ]
        )
        self.client = AttractionMCPClient()

    def execute(self, capability_id: str, params: Dict[str, Any]) -> Dict[str, Any]:
        if not self.can_execute(capability_id):
            raise ValueError(
                "Agent '{}' cannot execute capability '{}'".format(
                    self.agent_id, capability_id
                )
            )

        if capability_id == "attractions.book_museum_tickets":
            return self.client.buy_museum_tickets(params)

        if capability_id == "attractions.book_boat_tour":
            return self.client.book_boat_tour(params)

        if capability_id == "attractions.book_free_tour":
            return self.client.book_free_tour(params)

        raise ValueError("Unsupported capability '{}'".format(capability_id))

    def list_capabilities(self) -> List[str]:
        return list(self.executable_capabilities)