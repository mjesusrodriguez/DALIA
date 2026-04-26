from copy import deepcopy

from orchestrator.task_elaborator import elaborate_tasks
from orchestrator.task_planner import build_task_graph
from task_executor.state_manager import create_initial_state, increment_turn
from task_executor.executor import execute_task_graph


TEST_CASES = [
    "I want to book a hotel in Madrid and then reserve a restaurant there",
    "I want a cheap hotel in Madrid",
    "I want a hotel with late checkout",
    "I want to book in a restaurant",
    "I want to book a table in a vegetarian restaurant",
    "I want to book in an italian restaurant",
    "I want to book in a cheap vegetarian restaurant in Madrid"
]


SIMULATED_FOLLOWUPS = {
    "I want to book a hotel in Madrid and then reserve a restaurant there": "I prefer a cheap urban hotel",
    "I want a cheap hotel in Madrid": "I prefer an urban hotel",
    "I want a hotel with late checkout": "",
    "I want to book in a restaurant": "I want italian food",
    "I want to book a table in a vegetarian restaurant": "Option 1",
    "I want to book in an italian restaurant": "",
    "I want to book in a cheap vegetarian restaurant in Madrid": "Option 2"
}


def build_task_graph_dict(elaboration):
    graph = build_task_graph(elaboration)
    return {
        "nodes": [node.__dict__ for node in graph.nodes],
        "execution_order": graph.execution_order
    }


def print_task_graph(task_graph):
    print("\n=== TASK GRAPH ===")
    print("Nodes:")
    for node in task_graph["nodes"]:
        print(f"  - {node['id']} ({node['intent']})")
    print("Execution order:", task_graph["execution_order"])


def print_state_summary(state):
    print("\n=== STATE SUMMARY ===")
    print("Turn:", state.get("turn"))
    print("Current node:", state.get("current_node_id"))
    print("Completed nodes:", state.get("completed_nodes"))
    print("Pending nodes:", state.get("pending_nodes"))
    print("Global slots:", {
        k: v.get("value") for k, v in state.get("global_slots", {}).items()
    })
    print("Asked slots:", state.get("asked_slots", {}))
    print("Selected services:", {
        node_id: node_state.get("selected_service")
        for node_id, node_state in state.get("node_state", {}).items()
    })


def print_result_summary(result):
    print("\n=== RESULT ===")
    print("Status:", result.get("status"))

    if result.get("status") == "ask_disambiguation_slot":
        print("Node:", result.get("node_id"))
        print("Slots to ask:", result.get("slots_to_ask"))
        print("Candidate services:", result.get("candidate_services"))

    elif result.get("status") == "ask_user_choice":
        print("Node:", result.get("node_id"))
        print("Message:", result.get("message"))
        print("Options:")
        for option in result.get("options", []):
            print(
                f"  - option_id={option.get('option_id')} "
                f"service_id={option.get('service_id')} "
                f"tags={option.get('tags')} "
                f"description={option.get('description')}"
            )

    elif result.get("status") in {"completed", "partial"}:
        print(result)

    else:
        print(result)


def apply_simulated_followup(state, previous_result, followup_text):
    """
    Minimal simulation layer for continuing the dialogue after:
    - ask_disambiguation_slot
    - ask_user_choice

    This does not replace your real dialogue manager.
    It only helps with debugging executor behaviour.
    """
    if not followup_text:
        return

    if previous_result.get("status") == "ask_user_choice":
        # Very simple option parsing: "Option 1", "Option 2", etc.
        text = followup_text.strip().lower()
        if text.startswith("option"):
            try:
                selected_option_number = int(text.split()[-1])
                options = previous_result.get("options", [])
                selected = next(
                    (opt for opt in options if opt.get("option_id") == selected_option_number),
                    None
                )
                if selected:
                    node_id = previous_result.get("node_id")
                    state["node_state"][node_id]["selected_service"] = selected["service_id"]
            except Exception:
                pass

    # Save a very simple history turn
    state.setdefault("history", []).append({
        "assistant": str(previous_result),
        "user": followup_text
    })


def run_case(user_input: str) -> None:
    print("\n" + "=" * 90)
    print(f"[TEST INPUT] {user_input}")
    print("=" * 90)

    # 1. Elaborate tasks
    elaboration = elaborate_tasks(user_input)

    print("\n=== ELABORATION ===")
    print("Detected domains:", elaboration.detected_domains)
    print("Tasks:", elaboration.tasks)
    print("Main domain:", elaboration.main_domain)
    print("Active intent:", elaboration.active_intent)

    # 2. Build task graph
    task_graph = build_task_graph_dict(elaboration)
    print_task_graph(task_graph)

    # 3. Create initial dialogue state
    state = create_initial_state(task_graph)
    increment_turn(state)

    # 4. First execution
    print("\n--- FIRST EXECUTION ---")
    result = execute_task_graph(
        task_graph=task_graph,
        user_input=user_input,
        state=state
    )

    print_result_summary(result)
    print_state_summary(state)

    # 5. Optional second execution for debugging follow-up behaviour
    followup_text = SIMULATED_FOLLOWUPS.get(user_input, "")

    if result.get("status") in {"ask_disambiguation_slot", "ask_user_choice"} and followup_text:
        print("\n--- SIMULATED FOLLOW-UP ---")
        print("Follow-up user input:", followup_text)

        state_after_followup = deepcopy(state)
        apply_simulated_followup(state_after_followup, result, followup_text)
        increment_turn(state_after_followup)

        second_result = execute_task_graph(
            task_graph=task_graph,
            user_input=followup_text,
            state=state_after_followup
        )

        print_result_summary(second_result)
        print_state_summary(state_after_followup)


def main():
    for test_input in TEST_CASES:
        try:
            run_case(test_input)
        except Exception as e:
            print("\n[ERROR]")
            print(f"Input: {test_input}")
            print(f"Exception: {e}")


if __name__ == "__main__":
    main()