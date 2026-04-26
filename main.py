from orchestrator.task_elaborator import elaborate_tasks
from orchestrator.task_planner import build_task_graph


TEST_CASES = {
    "1": "I want to find a hotel in Paris and then book a room from July 10 to July 15.",
    "2": "Can you search for hotels in Rome and book one for next weekend?",
    "3": "I want to book a hotel in Madrid and then reserve a restaurant there.",
    "4": "First book me a hotel in Barcelona, and then find a restaurant nearby and reserve a table.",
    "5": "I want to book a hotel in Paris and also reserve a restaurant in London."
}


def run():
    print("\n=== TEST MENU ===")
    print("1. Intra-domain (find → book hotel)")
    print("2. Intra-domain (natural)")
    print("3. Cross-domain (hotel → restaurant)")
    print("4. Cross-domain (explicit order)")
    print("5. No dependency (Paris vs London)")
    print("0. Custom input")

    choice = input("\nSelect option: ").strip()

    if choice == "0":
        user_input = input("User: ")
    elif choice in TEST_CASES:
        user_input = TEST_CASES[choice]
        print(f"\n[TEST INPUT] {user_input}")
    else:
        print("Invalid option. Using default test.")
        user_input = TEST_CASES["1"]
        print(f"\n[TEST INPUT] {user_input}")

    # --- ELABORATION ---
    elaboration = elaborate_tasks(user_input)

    print("\n=== ELABORATION ===")
    print("Detected domains:", elaboration.detected_domains)
    print("Tasks:", elaboration.tasks)
    print("Main domain:", elaboration.main_domain)
    print("Active intent:", elaboration.active_intent)

    # --- PLANNING ---
    graph = build_task_graph(elaboration)

    print("\n=== TASK GRAPH ===")

    print("\nNodes:")
    for node in graph.nodes:
        print(f"- {node.id} ({node.intent})")

    print("\nEdges:")
    if graph.edges:
        for edge in graph.edges:
            print(f"- {edge[0]} -> {edge[1]}")
    else:
        print("No dependencies detected")

    print("\nExecution order:")
    for step, node_id in enumerate(graph.execution_order, 1):
        print(f"{step}. {node_id}")


if __name__ == "__main__":
    run()