from typing import Dict, List, Any, Set
import re

try:
    import spacy
    NLP = spacy.load("en_core_web_sm")
except Exception:
    NLP = None


def normalize(text: str) -> str:
    return text.strip().lower() if text else ""


def split_tag_text(tag_text: str) -> Set[str]:
    """
    Splits tag strings into:
    - comma-separated parts
    - full expressions
    - individual words for multiword tags
    Example:
        "free tour, walking"
    becomes:
        {"free tour", "walking", "free", "tour"}
    """
    results = set()

    if not tag_text:
        return results

    parts = [normalize(p) for p in tag_text.split(",") if normalize(p)]

    for part in parts:
        results.add(part)

        words = re.findall(r"\w+", part)
        results.update(words)

    return results


def extract_user_terms(user_input: str) -> Set[str]:
    """
    Extracts semantically relevant terms from user input.
    """
    if not user_input:
        return set()

    if NLP is not None:
        doc = NLP(user_input.lower())
        return {
            token.lemma_.strip()
            for token in doc
            if token.pos_ in ("ADJ", "NOUN", "PROPN") and not token.is_stop
        }

    return set(re.findall(r"\w+", user_input.lower()))


def extract_service_tag_terms(service: Dict[str, Any]) -> Set[str]:
    """
    Extracts terms from service tags.
    Supports:
    - ["vegetarian", "terrace"]
    - [{"name": "italian, italianfood"}]
    """
    terms = set()

    for tag in service.get("tags", []):
        if isinstance(tag, str):
            terms.update(split_tag_text(tag))
        elif isinstance(tag, dict):
            terms.update(split_tag_text(tag.get("name", "")))

    return {t for t in terms if t}


def extract_service_description_terms(service: Dict[str, Any]) -> Set[str]:
    """
    Extracts relevant terms from semantic_profile.description.
    """
    description = service.get("semantic_profile", {}).get("description", "")
    if not description:
        return set()

    if NLP is not None:
        doc = NLP(description.lower())
        return {
            token.lemma_.strip()
            for token in doc
            if token.pos_ in ("ADJ", "NOUN", "PROPN") and not token.is_stop
        }

    return set(re.findall(r"\w+", description.lower()))


def extract_service_terms(service: Dict[str, Any]) -> Dict[str, Set[str]]:
    """
    Keeps tag terms and description terms separate so they can be weighted differently.
    """
    return {
        "tag_terms": extract_service_tag_terms(service),
        "description_terms": extract_service_description_terms(service)
    }


def compute_term_frequencies(candidate_services: List[Dict[str, Any]]) -> Dict[str, int]:
    """
    Counts in how many candidate services each term appears.
    Terms appearing in many services are less discriminative.
    """
    freq: Dict[str, int] = {}

    for service in candidate_services:
        service_terms = extract_service_terms(service)
        all_terms = service_terms["tag_terms"].union(service_terms["description_terms"])

        for term in all_terms:
            freq[term] = freq.get(term, 0) + 1

    return freq


def rank_services_by_semantics(
    candidate_services: List[Dict[str, Any]],
    user_input: str
) -> List[Dict[str, Any]]:
    """
    Ranks candidate services using:
    - explicit tag overlap
    - description overlap
    - dynamic discriminative weighting based on term frequency
    """
    user_terms = extract_user_terms(user_input)
    term_frequencies = compute_term_frequencies(candidate_services)

    ranked = []

    for service in candidate_services:
        service_terms = extract_service_terms(service)

        matched_tag_terms = user_terms.intersection(service_terms["tag_terms"])
        matched_description_terms = user_terms.intersection(service_terms["description_terms"])

        score = 0.0

        # Tags are stronger evidence than free description text
        for term in matched_tag_terms:
            freq = term_frequencies.get(term, 1)
            score += 2.0 * (1.0 / freq)

        for term in matched_description_terms:
            freq = term_frequencies.get(term, 1)
            score += 1.0 * (1.0 / freq)

        ranked.append({
            "service": service,
            "semantic_score": score,
            "matched_tag_terms": sorted(list(matched_tag_terms)),
            "matched_description_terms": sorted(list(matched_description_terms))
        })

    ranked.sort(key=lambda x: x["semantic_score"], reverse=True)
    return ranked