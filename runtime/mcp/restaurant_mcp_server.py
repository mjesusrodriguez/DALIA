from typing import Optional
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("RestaurantMCP")


@mcp.tool()
def book_restaurant(
    provider: str,
    name: str,
    phone: str,
    date: str,
    time: str,
    diners: str,
    pricerange: Optional[str] = None,
    food: Optional[str] = None,
    location: Optional[str] = None,
    smoking: Optional[str] = None,
) -> dict:
    """
    Mock restaurant booking.
    """
    return {
        "mock": True,
        "provider": provider,
        "booking_confirmation": {
            "status": "confirmed",
            "restaurant": "Mock Restaurant",
            "name": name,
            "phone": phone,
            "date": date,
            "time": time,
            "diners": diners,
            "pricerange": pricerange,
            "food": food,
            "location": location,
            "smoking": smoking,
            "message": "Mock restaurant booking confirmed successfully."
        }
    }


@mcp.tool()
def restaurant_information(
    food: Optional[str] = None,
    pricerange: Optional[str] = None,
    location: Optional[str] = None,
    rating: Optional[str] = None,
    opening_hours: Optional[str] = None,
) -> dict:
    """
    Mock restaurant information.
    """
    return {
        "mock": True,
        "restaurant_information": [
            {
                "name": "Mock Vegetarian Place",
                "food": food or "vegetarian",
                "pricerange": pricerange or "moderate",
                "location": location or "city center",
                "rating": rating or "4.5",
                "opening_hours": opening_hours or "13:00-23:00"
            }
        ]
    }


@mcp.tool()
def order_food(
    food_items: str,
    payment_method: str,
    customer_name: str,
    phone_number: str,
    special_instructions: Optional[str] = None,
    delivery_address: Optional[str] = None,
    pricerange: Optional[str] = None,
    food: Optional[str] = None,
) -> dict:
    """
    Mock food order.
    """
    return {
        "mock": True,
        "order_confirmation": {
            "status": "confirmed",
            "customer_name": customer_name,
            "phone_number": phone_number,
            "food_items": food_items,
            "payment_method": payment_method,
            "delivery_address": delivery_address,
            "special_instructions": special_instructions,
            "pricerange": pricerange,
            "food": food,
            "message": "Mock food order created successfully."
        }
    }


if __name__ == "__main__":
    mcp.run(transport="streamable-http", port=8000)