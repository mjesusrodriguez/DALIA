from typing import Dict, List, Any
from db.mongo import MongoDB
from .tag_filter import rank_services_by_semantics


db = MongoDB()


def normalize(text: str) -> str:
    return text.strip().lower() if text else ""


def load_candidate_services_for_node(current_node: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    Loads candidate services from the domain DB for the intent of the current node.
    Prevents duplicates.
    """
    domain = current_node.get("domain", "")
    intent = normalize(current_node.get("intent", ""))

    services_collection = db.get_collection(domain, "services")
    all_services = list(services_collection.find({"paths": {"$exists": True}}))

    candidate_services = []
    seen_ids = set()

    for service_doc in all_services:
        matched = False

        for path_name, methods in service_doc.get("paths", {}).items():
            path_clean = normalize(path_name.lstrip("/"))

            if path_clean == intent:
                matched = True
                break

            for _, details in methods.items():
                operation_id = normalize(details.get("operationId", ""))
                if operation_id == intent:
                    matched = True
                    break

            if matched:
                break

        if matched:
            service_id = str(service_doc.get("_id", service_doc.get("service_id", "unknown")))
            if service_id not in seen_ids:
                candidate_services.append(service_doc)
                seen_ids.add(service_id)

    return candidate_services


def extract_xvalue_map_for_service(service_doc: Dict[str, Any], intent: str) -> Dict[str, Any]:
    """
    Extracts x-value parameters for the relevant intent in the service.
    """
    intent = normalize(intent)
    xvalue_map = {}

    for path_name, methods in service_doc.get("paths", {}).items():
        path_clean = normalize(path_name.lstrip("/"))

        for _, details in methods.items():
            operation_id = normalize(details.get("operationId", ""))

            if path_clean == intent or operation_id == intent:
                for param in details.get("parameters", []):
                    slot_name = param.get("name")
                    schema = param.get("schema", {})

                    if slot_name and "x-value" in schema:
                        xvalue_map[slot_name] = schema["x-value"]

    return xvalue_map


def get_known_discriminative_slots(
    state: Dict[str, Any],
    candidate_slot_names: List[str]
) -> Dict[str, Any]:
    """
    Returns only discriminative slots already known in global state.
    """
    known = {}

    for slot_name in candidate_slot_names:
        slot_data = state.get("global_slots", {}).get(slot_name, {})
        value = slot_data.get("value")

        if value not in ("", None, "null"):
            known[slot_name] = value

    return known


def matches_xvalue(expected_value: Any, actual_value: Any) -> bool:
    """
    Robust comparison for x-value:
    - scalar == scalar
    - scalar in list
    - list intersects list
    """
    if expected_value is None or actual_value is None:
        return False

    def norm_list(v):
        if isinstance(v, list):
            return [normalize(str(x)) for x in v]
        return [normalize(str(v))]

    expected_list = norm_list(expected_value)
    actual_list = norm_list(actual_value)

    return any(v in expected_list for v in actual_list)


def compute_slot_match_score(
    service_doc: Dict[str, Any],
    intent: str,
    known_slots: Dict[str, Any]
) -> int:
    """
    Scores a service by matching known discriminative slots against x-values.
    """
    xvalue_map = extract_xvalue_map_for_service(service_doc, intent)

    score = 0

    for slot_name, slot_value in known_slots.items():
        if slot_name in xvalue_map and matches_xvalue(xvalue_map[slot_name], slot_value):
            score += 1

    return score


def select_service_for_node(
    current_node: Dict[str, Any],
    state: Dict[str, Any],
    user_input: str,
    discriminative_slot_candidates: List[str]
) -> Dict[str, Any]:
    """
    Selects or narrows down services for the current node using:
    - semantic ranking
    - x-value matching with known discriminative slots
    """
    candidate_services = load_candidate_services_for_node(current_node)

    if not candidate_services:
        return {
            "status": "error",
            "message": f"No candidate services found for node '{current_node['id']}'"
        }

    semantic_ranked = rank_services_by_semantics(candidate_services, user_input)
    known_slots = get_known_discriminative_slots(state, discriminative_slot_candidates)

    scored_services = []

    for ranked_item in semantic_ranked:
        service = ranked_item["service"]

        semantic_score = ranked_item["semantic_score"]
        slot_match_score = compute_slot_match_score(
            service_doc=service,
            intent=current_node["intent"],
            known_slots=known_slots
        )

        final_score = semantic_score + (2 * slot_match_score)

        scored_services.append({
            "service": service,
            "semantic_score": semantic_score,
            "slot_match_score": slot_match_score,
            "final_score": final_score,
            "matched_tag_terms": ranked_item.get("matched_tag_terms", []),
            "matched_description_terms": ranked_item.get("matched_description_terms", [])
        })

    if not scored_services:
        return {
            "status": "error",
            "message": f"No scored services available for node '{current_node['id']}'"
        }

    scored_services.sort(key=lambda x: x["final_score"], reverse=True)

    best_score = scored_services[0]["final_score"]
    best_services = [s for s in scored_services if s["final_score"] == best_score]

    has_discriminative_evidence = bool(known_slots) or best_score > 0

    # ganador claro
    if len(best_services) == 1:
        return {
            "status": "selected",
            "selected_service": best_services[0]["service"],
            "ranking_trace": scored_services,
            "known_discriminative_slots": known_slots
        }

    # pocos empatados, pero solo si ya hay alguna evidencia útil
    if len(best_services) <= 3 and has_discriminative_evidence:
        return {
            "status": "need_user_choice",
            "candidate_services": [s["service"] for s in best_services],
            "ranking_trace": scored_services,
            "known_discriminative_slots": known_slots
        }

    # si no hay evidencia suficiente, seguir discriminando
    return {
        "status": "need_more_discrimination",
        "candidate_services": [s["service"] for s in best_services],
        "ranking_trace": scored_services,
        "known_discriminative_slots": known_slots
    }