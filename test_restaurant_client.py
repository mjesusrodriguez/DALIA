from runtime.mcp_clients.restaurant_mcp_client import RestaurantMCPClient


def main():
    client = RestaurantMCPClient("http://127.0.0.1:8000/mcp")

    result = client.book_restaurant({
        "provider": "5001",
        "name": "Maria",
        "phone": "123456789",
        "date": "2026-07-11",
        "time": "21:00",
        "diners": "2",
        "pricerange": "moderate",
        "food": "vegetarian",
        "location": "Madrid"
    })

    print(result)


if __name__ == "__main__":
    main()