from typing import Optional, Dict, List

from .domain_manager import classify_domain
from .intent_recognizer import recognize_intents
from .models import TaskElaborationResult


def _normalize_detected_domains(detected_domains) -> List[str]:
    if isinstance(detected_domains, str):
        return [detected_domains]
    return detected_domains or []


def _ensure_list(value) -> List[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [v for v in value if v]
    return [value] if value else []


def elaborate_tasks(
    user_input: str,
    domain: Optional[str] = None,
    intent: Optional[str] = None,
    tasks: Optional[Dict[str, List[str]]] = None
) -> TaskElaborationResult:
    """
    Elaborates tasks from the user input following the PPTalk logic,
    extended to support multiple intents per domain.

    Logic:
    1. If no domain is provided, detect all domains from the input.
    2. The main domain is the first detected one.
    3. If no tasks are provided, detect one or more intents per detected domain.
    4. The active intent is either the provided one or the first intent
       associated with the main domain.
    """

    tasks = tasks or {}

    # Phase 1: Domain detection
    if not domain:
        detected_domains = _normalize_detected_domains(classify_domain(user_input))
        main_domain = detected_domains[0] if detected_domains else ""
    else:
        detected_domains = [domain]
        main_domain = domain

    # Phase 2: Intent detection
    if not tasks:
        for detected_domain in detected_domains:
            if detected_domain and detected_domain.lower() != "out-of-domain":
                detected_intents = recognize_intents(user_input, detected_domain)
                tasks[detected_domain] = _ensure_list(detected_intents)

    # Defensive normalization
    normalized_tasks: Dict[str, List[str]] = {}
    for d, detected_intents in tasks.items():
        normalized_tasks[d] = _ensure_list(detected_intents)

    main_domain_intents = normalized_tasks.get(main_domain, [])
    active_intent = intent or (main_domain_intents[0] if main_domain_intents else "")
    active_intent = active_intent.lower() if active_intent else ""

    return TaskElaborationResult(
        user_input=user_input,
        detected_domains=detected_domains,
        main_domain=main_domain,
        tasks=normalized_tasks,
        active_intent=active_intent
    )