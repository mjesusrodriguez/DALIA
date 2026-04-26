from typing import Dict, Any, List

from .base_agent import BaseAgent
from ..mcp_clients.hotel_mcp_client import HotelMCPClient


class HotelAgent(BaseAgent):
    def __init__(self) -> None:
        super().__init__(
            agent_id="HotelAgent",
            executable_capabilities=[
                "hotels.find_hotels.standard",
                "hotels.find_hotels.advanced",
                "hotels.book_hotel_room.basic",
                "hotels.book_hotel_room.standard",
                "hotels.book_hotel_room.advanced",
            ]
        )
        self.client = HotelMCPClient()

    def execute(self, capability_id: str, params: Dict[str, Any]) -> Dict[str, Any]:
        if not self.can_execute(capability_id):
            raise ValueError(
                "Agent '{}' cannot execute capability '{}'".format(
                    self.agent_id, capability_id
                )
            )

        if capability_id in (
            "hotels.find_hotels.standard",
            "hotels.find_hotels.advanced",
        ):
            return self.client.find_hotels(params)

        if capability_id in (
            "hotels.book_hotel_room.basic",
            "hotels.book_hotel_room.standard",
            "hotels.book_hotel_room.advanced",
        ):
            return self.client.book_hotel_room(params)

        raise ValueError("Unsupported capability '{}'".format(capability_id))

    def list_capabilities(self) -> List[str]:
        return list(self.executable_capabilities)