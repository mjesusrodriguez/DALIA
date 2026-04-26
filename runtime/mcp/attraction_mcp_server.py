from typing import Optional
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("AttractionMCP")


def _standard_response(operation: str, payload: dict) -> dict:
    return {
        "status": "success",
        "mock": True,
        "operation": operation,
        "details": payload
    }


@mcp.tool()
def buy_museum_tickets(
    name: str,
    date: str,
    number_of_tickets: str,
    exhibit_preference: Optional[str] = None,
    special_access: Optional[str] = None,
    price_range: Optional[str] = None,
    guided_tour: Optional[str] = None,
) -> dict:
    return _standard_response(
        operation="buy_museum_tickets",
        payload={
            "attraction_booking_confirmation": {
                "status": "confirmed",
                "name": name,
                "date": date,
                "number_of_tickets": number_of_tickets,
                "exhibit_preference": exhibit_preference,
                "special_access": special_access,
                "price_range": price_range,
                "guided_tour": guided_tour,
                "message": "Mock museum booking confirmed successfully."
            }
        }
    )


@mcp.tool()
def book_boat_tour(
    name: str,
    date: str,
    boat_type: str,
    meal_included: Optional[str] = None,
    departure_time: Optional[str] = None,
    pricerange: Optional[str] = None,
    guided_tour: Optional[str] = None,
) -> dict:
    return _standard_response(
        operation="book_boat_tour",
        payload={
            "attraction_booking_confirmation": {
                "status": "confirmed",
                "name": name,
                "date": date,
                "boat_type": boat_type,
                "meal_included": meal_included,
                "departure_time": departure_time,
                "pricerange": pricerange,
                "guided_tour": guided_tour,
                "message": "Mock boat tour booking confirmed successfully."
            }
        }
    )


@mcp.tool()
def book_free_tour(
    name: str,
    date: str,
    duration: Optional[str] = None,
    group_size: Optional[str] = None,
    meeting_point: Optional[str] = None,
    pricerange: Optional[str] = None,
    guided_tour: Optional[str] = None,
) -> dict:
    return _standard_response(
        operation="book_free_tour",
        payload={
            "attraction_booking_confirmation": {
                "status": "confirmed",
                "name": name,
                "date": date,
                "duration": duration,
                "group_size": group_size,
                "meeting_point": meeting_point,
                "pricerange": pricerange,
                "guided_tour": guided_tour,
                "message": "Mock free tour booking confirmed successfully."
            }
        }
    )


if __name__ == "__main__":
    mcp.run(transport="streamable-http", port=8002)