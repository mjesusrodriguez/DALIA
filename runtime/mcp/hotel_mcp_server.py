from typing import Optional
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("HotelMCP")


def _standard_response(operation: str, provider: str, payload: dict) -> dict:
    return {
        "status": "success",
        "mock": True,
        "operation": operation,
        "provider": provider,
        "details": payload
    }


@mcp.tool()
def find_hotels(
    provider: str,
    location: str,
    checkin_date: str,
    checkout_date: str,
    pricerange: Optional[str] = None,
    room_type: Optional[str] = None,
    stars: Optional[str] = None,
    hotel_type: Optional[str] = None,
    amenities: Optional[str] = None,
    accessibility_needs: Optional[str] = None,
) -> dict:
    """
    Mock hotel search.
    provider can be:
    - 5004_search
    - 5005_advanced
    """
    if provider not in ("5004_search", "5005_advanced"):
        return {"status": "error", "mock": True, "message": "Unknown provider"}

    return _standard_response(
        operation="find_hotels",
        provider=provider,
        payload={
            "location": location,
            "checkin_date": checkin_date,
            "checkout_date": checkout_date,
            "filters": {
                "pricerange": pricerange,
                "room_type": room_type,
                "stars": stars,
                "hotel_type": hotel_type,
                "amenities": amenities,
                "accessibility_needs": accessibility_needs,
            },
            "hotel_list": [
                {
                    "hotel_name": "Mock Hotel One",
                    "city": location,
                    "stars": stars or "4",
                    "room_type": room_type or "double"
                },
                {
                    "hotel_name": "Mock Hotel Two",
                    "city": location,
                    "stars": stars or "3",
                    "room_type": room_type or "single"
                }
            ]
        }
    )


@mcp.tool()
def book_hotel_room(
    provider: str,
    name: str,
    phone: str,
    checkin_date: str,
    checkout_date: str,
    room_type: str,
    pricerange: Optional[str] = None,
    special_requests: Optional[str] = None,
    stars: Optional[str] = None,
    hotel_type: Optional[str] = None,
    email: Optional[str] = None,
    number_of_guests: Optional[str] = None,
    payment_method: Optional[str] = None,
    room_view: Optional[str] = None,
    amenities: Optional[str] = None,
    accessibility_needs: Optional[str] = None,
) -> dict:
    """
    Mock hotel booking.
    provider can be:
    - 5004_basic
    - 5004_search
    - 5005_advanced
    """
    if provider not in ("5004_basic", "5004_search", "5005_advanced"):
        return {"status": "error", "mock": True, "message": "Unknown provider"}

    return _standard_response(
        operation="book_hotel_room",
        provider=provider,
        payload={
            "hotel_booking_confirmation": {
                "status": "confirmed",
                "guest_name": name,
                "phone": phone,
                "email": email,
                "checkin_date": checkin_date,
                "checkout_date": checkout_date,
                "room_type": room_type,
                "number_of_guests": number_of_guests,
                "payment_method": payment_method,
                "pricerange": pricerange,
                "special_requests": special_requests,
                "stars": stars,
                "hotel_type": hotel_type,
                "room_view": room_view,
                "amenities": amenities,
                "accessibility_needs": accessibility_needs,
                "message": "Mock hotel booking confirmed successfully."
            }
        }
    )


if __name__ == "__main__":
    mcp.run(transport="streamable-http", port=8001)