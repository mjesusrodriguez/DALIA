from runtime.agents.restaurant_agent import RestaurantAgent


def main():
    agent = RestaurantAgent()

    result = agent.execute(
        "restaurants.book_restaurant.5001",
        {
            "provider": "5001",
            "name": "Maria",
            "phone": "123456789",
            "date": "2026-07-11",
            "time": "21:00",
            "diners": "2",
            "pricerange": "moderate",
            "food": "vegetarian",
            "location": "Madrid"
        }
    )

    print(result)


if __name__ == "__main__":
    main()