import re
from dataclasses import dataclass
from typing import Dict, List, Any, Set, Tuple

from db.mongo import MongoDB
from .tag_filter import rank_services_by_semantics

try:
    import spacy
    NLP = spacy.load("en_core_web_sm")
except Exception:
    NLP = None


db = MongoDB()


@dataclass
class SlotScore:
    slot: str
    score: float
    components: Dict[str, float]


def normalize(text: str) -> str:
    return text.strip().lower() if text else ""


def tokenize_ngrams(text: str) -> Set[str]:
    text = normalize(text)
    if not text:
        return set()

    if NLP is not None:
        tokens = [t.text for t in NLP(text) if not t.is_space]
    else:
        tokens = re.findall(r"\w+", text)

    unigrams = tokens
    bigrams = [" ".join(tokens[i:i + 2]) for i in range(len(tokens) - 1)]
    trigrams = [" ".join(tokens[i:i + 3]) for i in range(len(tokens) - 2)]

    return set(unigrams + bigrams + trigrams)


def extract_text_terms(text: str) -> Set[str]:
    if not text:
        return set()

    if NLP is not None:
        doc = NLP(text.lower())
        return {
            token.lemma_.strip()
            for token in doc
            if token.pos_ in ("ADJ", "NOUN", "PROPN") and not token.is_stop
        }

    return set(re.findall(r"\w+", text.lower()))


def extract_service_semantic_terms(service_doc: Dict[str, Any]) -> Set[str]:
    terms = set()

    for tag_entry in service_doc.get("tags", []):
        if isinstance(tag_entry, dict):
            tag_name = tag_entry.get("name", "")
            for t in tag_name.split(","):
                t = normalize(t)
                if t:
                    terms.add(t)
        elif isinstance(tag_entry, str):
            terms.add(normalize(tag_entry))

    semantic_profile = service_doc.get("semantic_profile", {})
    if isinstance(semantic_profile, dict):
        description = semantic_profile.get("description", "")
        terms.update(extract_text_terms(description))

    return {t for t in terms if t}


def service_supports_intent(service_doc: Dict[str, Any], intent: str) -> bool:
    target_intent = normalize(intent)

    for path_name, methods in service_doc.get("paths", {}).items():
        path_clean = normalize(path_name.lstrip("/"))
        if path_clean == target_intent:
            return True

        for _, details in methods.items():
            operation_id = normalize(details.get("operationId", ""))
            if operation_id == target_intent:
                return True

    return False


def load_candidate_services_for_node(current_node: Dict[str, Any]) -> List[Dict[str, Any]]:
    domain = current_node.get("domain", "")
    intent = current_node.get("intent", "")

    services_collection = db.get_collection(domain, "services")
    all_services = list(services_collection.find({"paths": {"$exists": True}}))

    candidate_services = []
    for service_doc in all_services:
        if service_supports_intent(service_doc, intent):
            candidate_services.append(service_doc)

    return candidate_services


def prefilter_promising_services(candidate_services: List[Dict[str, Any]], user_input: str) -> List[Dict[str, Any]]:
    """
    First keep the most promising services semantically, then compute top slots over them.
    """
    if not candidate_services:
        return []

    ranked = rank_services_by_semantics(candidate_services, user_input)
    if not ranked:
        return candidate_services

    best_score = ranked[0]["semantic_score"]
    best_group = [r["service"] for r in ranked if r["semantic_score"] == best_score]

    if best_score == 0:
        return candidate_services

    return best_group


def extract_service_parameters(service_doc: Dict[str, Any], intent: str) -> List[Dict[str, Any]]:
    params = []
    target_intent = normalize(intent)

    for path_name, methods in service_doc.get("paths", {}).items():
        path_clean = normalize(path_name.lstrip("/"))

        for _, details in methods.items():
            operation_id = normalize(details.get("operationId", ""))

            if path_clean == target_intent or operation_id == target_intent:
                params.extend(details.get("parameters", []))

    return params


def build_parameter_catalog(
    current_node: Dict[str, Any],
    candidate_services: List[Dict[str, Any]]
) -> Dict[str, Dict[str, Any]]:
    catalog: Dict[str, Dict[str, Any]] = {}
    intent = current_node.get("intent", "")

    for service_doc in candidate_services:
        semantic_terms = extract_service_semantic_terms(service_doc)
        params = extract_service_parameters(service_doc, intent)

        seen_in_this_service = set()

        for param in params:
            slot_name = param.get("name")
            if not slot_name:
                continue

            if slot_name not in catalog:
                catalog[slot_name] = {
                    "service_frequency": 0,
                    "user_frequency": 0,
                    "has_xvalue_count": 0,
                    "required_count": 0,
                    "enum_count": 0,
                    "values": set(),
                    "semantic_terms": set()
                }

            item = catalog[slot_name]

            if slot_name not in seen_in_this_service:
                item["service_frequency"] += 1
                seen_in_this_service.add(slot_name)

            item["semantic_terms"].update(semantic_terms)

            if param.get("required", False):
                item["required_count"] += 1

            schema = param.get("schema", {})
            x_value = schema.get("x-value")

            if x_value is not None:
                item["has_xvalue_count"] += 1
                if isinstance(x_value, list):
                    item["values"].update({normalize(str(v)) for v in x_value})
                else:
                    item["values"].add(normalize(str(x_value)))

            enum_values = schema.get("enum", [])
            if enum_values:
                item["enum_count"] += 1
                item["values"].update({normalize(str(v)) for v in enum_values})

    return catalog


def update_user_frequency_from_input(parameter_catalog: Dict[str, Dict[str, Any]], user_input: str) -> None:
    ngrams = tokenize_ngrams(user_input)

    for slot_name, meta in parameter_catalog.items():
        slot_mentioned = normalize(slot_name) in ngrams
        value_mentioned = any(v in ngrams for v in meta.get("values", set()))

        if slot_mentioned or value_mentioned:
            meta["user_frequency"] += 1


def compute_node_relevance(slot_name: str, current_node: Dict[str, Any]) -> float:
    score = 0.0

    if slot_name in current_node.get("inputs", []):
        score += 0.8

    return score


def compute_coverage_balance(service_frequency: float, candidate_service_count: int) -> float:
    if candidate_service_count <= 1:
        return 0.0

    ratio = service_frequency / candidate_service_count

    if 0.3 <= ratio < 1.0:
        return 1.2

    if ratio == 1.0:
        return -1.0

    return 0.3


def compute_discriminative_power(
    slot_name: str,
    parameter_catalog: Dict[str, Dict[str, Any]],
    candidate_service_count: int
) -> float:
    """
    PPTalk-aligned discriminative power:
    x-value is the strongest signal.
    Enum is supportive, but weaker.
    """
    meta = parameter_catalog.get(slot_name, {})

    service_frequency = float(meta.get("service_frequency", 0))
    has_xvalue_count = float(meta.get("has_xvalue_count", 0))
    enum_count = float(meta.get("enum_count", 0))
    value_count = float(len(meta.get("values", set())))

    score = 0.0

    # Main PPTalk signal: discriminative parameter
    if has_xvalue_count > 0:
        score += 4.0

    # Supportive only: slot has constrained vocabulary
    if enum_count > 0:
        score += 0.8

    # Helpful, but much weaker than x-value
    if value_count > 0:
        score += min(1.0, 0.2 * value_count)

    score += compute_coverage_balance(service_frequency, candidate_service_count)

    # Penalize ubiquitous non-discriminative operational fields
    if candidate_service_count > 0 and service_frequency == candidate_service_count:
        if has_xvalue_count == 0 and enum_count == 0 and value_count == 0:
            score -= 3.5

    # Extra penalty: if the slot never appears with x-value in any candidate,
    # it should not dominate true discriminative slots
    if has_xvalue_count == 0:
        score -= 1.0

    return score


def compute_semantic_evidence(
    slot_name: str,
    parameter_catalog: Dict[str, Dict[str, Any]],
    user_input: str
) -> float:
    user_terms = tokenize_ngrams(user_input)
    service_terms = parameter_catalog.get(slot_name, {}).get("semantic_terms", set())

    overlap = user_terms.intersection(service_terms)
    if not overlap:
        return 0.0

    return min(1.0, 0.3 * len(overlap))


def compute_penalties(
    slot_name: str,
    global_slots: Dict[str, Dict[str, Any]],
    asked_slots: Dict[str, Dict[str, Any]],
    current_turn: int
) -> Tuple[float, float]:
    already_known_penalty = 0.0
    recently_asked_penalty = 0.0

    if slot_name in global_slots and global_slots[slot_name].get("value") not in ("", None, "null"):
        already_known_penalty = 4.0

    if slot_name in asked_slots:
        last_turn = asked_slots[slot_name].get("last_turn", -999)
        times = asked_slots[slot_name].get("times", 1)

        if current_turn - last_turn <= 2:
            recently_asked_penalty += 2.5
        elif current_turn - last_turn <= 5:
            recently_asked_penalty += 1.0

        recently_asked_penalty += 0.5 * max(0, times - 1)

    return already_known_penalty, recently_asked_penalty


def rank_top_slots_for_node(
    current_node: Dict[str, Any],
    user_input: str,
    global_slots: Dict[str, Dict[str, Any]],
    asked_slots: Dict[str, Dict[str, Any]],
    current_turn: int,
    top_k: int = 2
) -> List[SlotScore]:
    """
    Main DALIA slot ranking function.
    Returns the top-k most useful missing slots for service selection.
    Prioritizes PPTalk discriminative parameters (x-value).
    """
    candidate_services = load_candidate_services_for_node(current_node)
    candidate_services = prefilter_promising_services(candidate_services, user_input)
    candidate_service_count = len(candidate_services)

    parameter_catalog = build_parameter_catalog(current_node, candidate_services)
    update_user_frequency_from_input(parameter_catalog, user_input)

    ranked_slots: List[SlotScore] = []

    for slot_name, meta in parameter_catalog.items():
        service_frequency = float(meta.get("service_frequency", 0))
        user_frequency = float(meta.get("user_frequency", 0))
        node_relevance = compute_node_relevance(slot_name, current_node)
        discriminative_power = compute_discriminative_power(
            slot_name,
            parameter_catalog,
            candidate_service_count
        )
        semantic_evidence = compute_semantic_evidence(slot_name, parameter_catalog, user_input)
        already_known_penalty, recently_asked_penalty = compute_penalties(
            slot_name,
            global_slots,
            asked_slots,
            current_turn
        )

        score = (
            0.3 * service_frequency +
            1.2 * user_frequency +
            0.7 * node_relevance +
            3.2 * discriminative_power +
            0.6 * semantic_evidence -
            1.0 * already_known_penalty -
            1.0 * recently_asked_penalty
        )

        if slot_name in global_slots and global_slots[slot_name].get("value") not in ("", None, "null"):
            continue

        ranked_slots.append(
            SlotScore(
                slot=slot_name,
                score=score,
                components={
                    "service_frequency": service_frequency,
                    "user_frequency": user_frequency,
                    "node_relevance": node_relevance,
                    "discriminative_power": discriminative_power,
                    "semantic_evidence": semantic_evidence,
                    "already_known_penalty": already_known_penalty,
                    "recently_asked_penalty": recently_asked_penalty,
                    "has_xvalue_count": float(meta.get("has_xvalue_count", 0)),
                    "enum_count": float(meta.get("enum_count", 0))
                }
            )
        )

    ranked_slots.sort(key=lambda x: x.score, reverse=True)
    return ranked_slots[:top_k]