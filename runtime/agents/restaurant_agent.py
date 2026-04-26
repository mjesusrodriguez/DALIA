from typing import Dict, Any, List

from .base_agent import BaseAgent
from ..mcp_clients.restaurant_mcp_client import RestaurantMCPClient


class RestaurantAgent(BaseAgent):
    def __init__(self) -> None:
        super().__init__(
            agent_id="RestaurantAgent",
            executable_capabilities=[
                "restaurants.book_restaurant.5001",
                "restaurants.book_restaurant.5002",
                "restaurants.book_restaurant.5003",
                "restaurants.restaurant_information.5002",
                "restaurants.order_food.5001",
            ]
        )
        self.client = RestaurantMCPClient()

    def execute(self, capability_id: str, params: Dict[str, Any]) -> Dict[str, Any]:
        if not self.can_execute(capability_id):
            raise ValueError(
                "Agent '{}' cannot execute capability '{}'".format(
                    self.agent_id, capability_id
                )
            )

        if capability_id in (
            "restaurants.book_restaurant.5001",
            "restaurants.book_restaurant.5002",
            "restaurants.book_restaurant.5003",
        ):
            return self.client.book_restaurant(params)

        if capability_id == "restaurants.restaurant_information.5002":
            return self.client.restaurant_information(params)

        if capability_id == "restaurants.order_food.5001":
            return self.client.order_food(params)

        raise ValueError("Unsupported capability '{}'".format(capability_id))

    def list_capabilities(self) -> List[str]:
        return list(self.executable_capabilities)