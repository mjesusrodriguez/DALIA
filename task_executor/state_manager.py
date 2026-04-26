from typing import Dict, Any, Optional


def create_initial_state(task_graph: Dict[str, Any]) -> Dict[str, Any]:
    node_ids = [node["id"] for node in task_graph.get("nodes", [])]
    execution_order = task_graph.get("execution_order", [])

    return {
        "turn": 0,
        "current_node_id": execution_order[0] if execution_order else None,
        "completed_nodes": [],
        "pending_nodes": list(execution_order),
        "global_slots": {},
        "asked_slots": {},
        "node_state": {
            node_id: {
                "status": "pending",
                "filled_inputs": {},
                "selected_service": None,
                "selected_capability": None,
                "selected_agent": None
            }
            for node_id in node_ids
        },
        "execution_results": {},
        "history": []
    }


def increment_turn(state: Dict[str, Any]) -> None:
    state["turn"] += 1


def get_current_turn(state: Dict[str, Any]) -> int:
    return state.get("turn", 0)


def get_current_node_id(state: Dict[str, Any]) -> Optional[str]:
    return state.get("current_node_id")


def set_current_node_id(state: Dict[str, Any], node_id: Optional[str]) -> None:
    state["current_node_id"] = node_id


def update_global_slot(
    state: Dict[str, Any],
    slot_name: str,
    value: Any,
    turn: int,
    source: str = "user",
    confirmed: bool = True
) -> None:
    state["global_slots"][slot_name] = {
        "value": value,
        "confirmed": confirmed,
        "source": source,
        "turn": turn
    }


def get_global_slot_value(state: Dict[str, Any], slot_name: str) -> Any:
    slot = state.get("global_slots", {}).get(slot_name)
    if not slot:
        return None
    return slot.get("value")


def mark_slot_as_asked(state: Dict[str, Any], slot_name: str, turn: int) -> None:
    asked = state["asked_slots"].get(slot_name, {"times": 0, "last_turn": -1})
    asked["times"] += 1
    asked["last_turn"] = turn
    state["asked_slots"][slot_name] = asked


def update_node_filled_input(state: Dict[str, Any], node_id: str, slot_name: str, value: Any) -> None:
    state["node_state"][node_id]["filled_inputs"][slot_name] = value


def update_node_selection(
    state: Dict[str, Any],
    node_id: str,
    selected_service: Optional[str] = None,
    selected_capability: Optional[str] = None,
    selected_agent: Optional[str] = None
) -> None:
    if selected_service is not None:
        state["node_state"][node_id]["selected_service"] = selected_service
    if selected_capability is not None:
        state["node_state"][node_id]["selected_capability"] = selected_capability
    if selected_agent is not None:
        state["node_state"][node_id]["selected_agent"] = selected_agent


def mark_node_completed(state: Dict[str, Any], node_id: str) -> None:
    state["node_state"][node_id]["status"] = "completed"

    if node_id not in state["completed_nodes"]:
        state["completed_nodes"].append(node_id)

    if node_id in state["pending_nodes"]:
        state["pending_nodes"].remove(node_id)

    if state["pending_nodes"]:
        state["current_node_id"] = state["pending_nodes"][0]
    else:
        state["current_node_id"] = None


def store_execution_result(state: Dict[str, Any], node_id: str, result: Dict[str, Any]) -> None:
    state["execution_results"][node_id] = result


def append_history(
    state: Dict[str, Any],
    user_text: str = "",
    assistant_text: str = ""
) -> None:
    state["history"].append({
        "turn": state["turn"],
        "user": user_text,
        "assistant": assistant_text
    })


def apply_slot_filling_results(
    state: Dict[str, Any],
    node_id: str,
    slot_results: Dict[str, Dict[str, Any]],
    turn: int,
    source: str = "user"
) -> None:
    """
    Applies slot filling results to:
    - global_slots
    - node_state[node_id]["filled_inputs"]

    Only stores slots with status:
    - confirmed
    - updated
    """
    for slot_name, slot_data in slot_results.items():
        value = slot_data.get("value")
        status = slot_data.get("status", "unknown")

        if status in ("confirmed", "updated") and value not in ("", None, "null"):
            state["global_slots"][slot_name] = {
                "value": value,
                "confirmed": True,
                "source": source,
                "turn": turn
            }

            state["node_state"][node_id]["filled_inputs"][slot_name] = value

def set_selected_service(state: Dict[str, Any], node_id: str, service_id: str) -> None:
    state["node_state"][node_id]["selected_service"] = service_id