from typing import Dict, Any, List, Optional

from bson import ObjectId

from db.mongo import MongoDB

from .slot_ranking import rank_top_slots_for_node
from .slot_filling import slot_filling_for_node
from .service_selector import select_service_for_node
from .state_manager import (
    get_current_node_id,
    apply_slot_filling_results,
    mark_slot_as_asked,
    update_node_selection,
    store_execution_result,
    mark_node_completed
)

db = MongoDB()


def build_node_index(task_graph: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    """
    Converts task_graph["nodes"] into a dictionary indexed by node id.
    """
    return {node["id"]: node for node in task_graph.get("nodes", [])}


def load_service_by_id(domain: str, service_id: str) -> Optional[Dict[str, Any]]:
    """
    Loads a service document from the domain DB by its id.
    """
    services_collection = db.get_collection(domain, "services")

    try:
        return services_collection.find_one({"_id": ObjectId(service_id)})
    except Exception:
        return services_collection.find_one({"service_id": service_id})


def get_missing_required_slots(node: Dict[str, Any], state: Dict[str, Any]) -> List[str]:
    """
    Returns missing inputs for the current node.

    In this version, we do NOT use these slots to block execution after service
    selection. They are only used for optional enrichment before executing.
    """
    missing = []

    for slot_name in node.get("inputs", []):
        slot_value = state.get("global_slots", {}).get(slot_name, {}).get("value")
        if slot_value in ("", None, "null"):
            missing.append(slot_name)

    return missing


def execute_mock_service(
    node: Dict[str, Any],
    selected_service: Dict[str, Any],
    state: Dict[str, Any]
) -> Dict[str, Any]:
    """
    Temporary mock execution result.
    Later this will call the selected MCP server / agent.
    """
    return {
        "status": "executed",
        "mock": True,
        "node": node["id"],
        "service_id": str(selected_service.get("_id", selected_service.get("service_id", "unknown"))),
        "domain": node.get("domain"),
        "intent": node.get("intent"),
        "used_slots": state["node_state"][node["id"]]["filled_inputs"]
    }


def execute_task_graph(
    task_graph: Dict[str, Any],
    user_input: str,
    state: Dict[str, Any]
) -> Dict[str, Any]:
    """
    Main DALIA executor.

    Logic:
    1. Get current node
    2. If a service is already selected for the node, reuse it
    3. Otherwise:
       - compute top discriminative slots
       - partial slot filling
       - service selection
       - ask for more discrimination / ask user choice / select
    4. Once service is selected:
       - optional final slot filling (non-blocking)
       - execute
    """
    node_index = build_node_index(task_graph)
    current_node_id = get_current_node_id(state)

    if not current_node_id:
        return {
            "status": "completed",
            "results": state.get("execution_results", {})
        }

    current_node = node_index.get(current_node_id)
    if not current_node:
        return {
            "status": "error",
            "message": f"Current node '{current_node_id}' not found in task graph."
        }

    print(f"\n[EXECUTOR] Processing node: {current_node['id']}")

    # --------------------------------------------------
    # 0. Reuse previously selected service if it exists
    # --------------------------------------------------
    selected_service_id = state.get("node_state", {}).get(current_node_id, {}).get("selected_service")
    selected_service = None

    if selected_service_id:
        selected_service = load_service_by_id(current_node["domain"], selected_service_id)
        print("[EXECUTOR] Reusing selected service:", selected_service_id)

    # --------------------------------------------------
    # 1. If no service selected yet, do discriminative phase
    # --------------------------------------------------
    if selected_service is None:
        top_slots = rank_top_slots_for_node(
            current_node=current_node,
            user_input=user_input,
            global_slots=state["global_slots"],
            asked_slots=state["asked_slots"],
            current_turn=state["turn"],
            top_k=2
        )

        candidate_slot_names = [slot_score.slot for slot_score in top_slots]
        print("[EXECUTOR] Top discriminative slots:", candidate_slot_names)

        # Partial slot filling only for discriminative slots
        if candidate_slot_names:
            slot_results = slot_filling_for_node(
                user_input=user_input,
                missing_slots=candidate_slot_names,
                current_node=current_node,
                state=state
            )

            print("[EXECUTOR] Partial slot filling results:", slot_results)

            apply_slot_filling_results(
                state=state,
                node_id=current_node["id"],
                slot_results=slot_results,
                turn=state["turn"],
                source="user"
            )

        # Try selecting service
        selection_result = select_service_for_node(
            current_node=current_node,
            state=state,
            user_input=user_input,
            discriminative_slot_candidates=candidate_slot_names
        )

        print("[EXECUTOR] Service selection result:", selection_result["status"])

        # ----------------------------------------------
        # 1A. Need another discriminative slot
        # ----------------------------------------------
        if selection_result["status"] == "need_more_discrimination":
            slots_to_ask = []

            for slot_name in candidate_slot_names:
                slot_value = state.get("global_slots", {}).get(slot_name, {}).get("value")
                if slot_value in ("", None, "null"):
                    slots_to_ask.append(slot_name)

            if not slots_to_ask:
                # fallback: ask another unknown input, but only as disambiguation support
                for slot_name in current_node.get("inputs", []):
                    slot_value = state.get("global_slots", {}).get(slot_name, {}).get("value")
                    if slot_value in ("", None, "null"):
                        slots_to_ask.append(slot_name)
                        break

            for slot_name in slots_to_ask:
                mark_slot_as_asked(state, slot_name, state["turn"])

            return {
                "status": "ask_disambiguation_slot",
                "node_id": current_node["id"],
                "slots_to_ask": slots_to_ask,
                "candidate_services": [
                    str(s.get("_id", s.get("service_id", "unknown")))
                    for s in selection_result.get("candidate_services", [])
                ]
            }

        # ----------------------------------------------
        # 1B. Need direct user choice
        # ----------------------------------------------
        if selection_result["status"] == "need_user_choice":
            candidate_services = selection_result.get("candidate_services", [])

            service_options = []
            for idx, service in enumerate(candidate_services, start=1):
                service_options.append({
                    "option_id": idx,
                    "service_id": str(service.get("_id", service.get("service_id", "unknown"))),
                    "tags": service.get("tags", []),
                    "description": service.get("semantic_profile", {}).get("description", "")
                })

            return {
                "status": "ask_user_choice",
                "node_id": current_node["id"],
                "message": "Several services match the request. Please choose one of the following options.",
                "options": service_options
            }

        # ----------------------------------------------
        # 1C. Error
        # ----------------------------------------------
        if selection_result["status"] == "error":
            return selection_result

        # ----------------------------------------------
        # 1D. Selected
        # ----------------------------------------------
        if selection_result["status"] != "selected":
            return {
                "status": "error",
                "message": f"Unexpected selection status: {selection_result['status']}"
            }

        selected_service = selection_result["selected_service"]

        update_node_selection(
            state=state,
            node_id=current_node["id"],
            selected_service=str(selected_service.get("_id", selected_service.get("service_id", "unknown")))
        )

        print("[EXECUTOR] Selected service:", selected_service.get("_id", selected_service.get("service_id", "unknown")))

    # --------------------------------------------------
    # 2. Optional final slot filling after service selection
    # --------------------------------------------------
    still_missing_required = get_missing_required_slots(current_node, state)

    print("[EXECUTOR] Missing inputs after service selection (non-blocking):", still_missing_required)

    if still_missing_required:
        final_slot_results = slot_filling_for_node(
            user_input=user_input,
            missing_slots=still_missing_required,
            current_node=current_node,
            state=state
        )

        print("[EXECUTOR] Final slot filling results:", final_slot_results)

        apply_slot_filling_results(
            state=state,
            node_id=current_node["id"],
            slot_results=final_slot_results,
            turn=state["turn"],
            source="user"
        )

    # --------------------------------------------------
    # 3. Execute selected service (mock)
    # --------------------------------------------------
    result = execute_mock_service(current_node, selected_service, state)

    store_execution_result(state, current_node["id"], result)
    mark_node_completed(state, current_node["id"])

    # --------------------------------------------------
    # 4. Continue or finish
    # --------------------------------------------------
    if state.get("current_node_id") is not None:
        return {
            "status": "partial",
            "completed_node": current_node["id"],
            "result": result,
            "next_node": state["current_node_id"]
        }

    return {
        "status": "completed",
        "results": state["execution_results"]
    }