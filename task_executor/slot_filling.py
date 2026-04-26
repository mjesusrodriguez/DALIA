import json
import os
from typing import Dict, List, Any, Optional

import openai

from orchestrator.config import configure_openai


def safe_json_loads(text: str) -> Dict[str, Any]:
    """
    Safely parses a JSON string.
    Returns {} if parsing fails.
    """
    try:
        return json.loads(text)
    except Exception:
        return {}


def build_recent_history_summary(history: List[Dict[str, Any]], max_turns: int = 6) -> str:
    """
    Builds a compact conversational history using only the most recent turns.
    This avoids sending the whole dialogue every time.
    """
    if not history:
        return "No previous conversation history."

    recent = history[-max_turns:]
    lines = []

    for turn in recent:
        user_text = turn.get("user", "")
        assistant_text = turn.get("assistant", "")

        if user_text:
            lines.append(f"User: {user_text}")
        if assistant_text:
            lines.append(f"Assistant: {assistant_text}")

    return "\n".join(lines) if lines else "No previous conversation history."


def build_confirmed_slots_summary(global_slots: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    """
    Extracts already confirmed slot values from dialogue state.
    """
    confirmed = {}

    for slot_name, slot_data in global_slots.items():
        value = slot_data.get("value")
        confirmed_flag = slot_data.get("confirmed", False)

        if confirmed_flag and value not in ("", None, "null"):
            confirmed[slot_name] = value

    return confirmed


def build_slot_filling_messages(
    user_input: str,
    missing_slots: List[str],
    current_node: Dict[str, Any],
    state: Dict[str, Any]
) -> List[Dict[str, str]]:
    """
    Builds the prompt for slot filling in DALIA.
    """
    confirmed_slots = build_confirmed_slots_summary(state.get("global_slots", {}))
    history_summary = build_recent_history_summary(state.get("history", []))
    domain = current_node.get("domain", "")
    intent = current_node.get("intent", "")
    node_id = current_node.get("id", "")

    system_prompt = (
        "You are a slot extraction module for a task-oriented dialogue system. "
        "Your job is to extract values only for the missing slots of the current task node. "
        "Use the current user input as the main source of truth, but also use the recent conversation history "
        "and the already confirmed slots as context. "
        "Do not invent values. "
        "Do not overwrite already confirmed values unless the user is clearly correcting them. "
        "If a value is not explicitly or reliably implied, return null."
    )

    user_prompt = (
        f"Current node id: {node_id}\n"
        f"Domain: {domain}\n"
        f"Intent: {intent}\n\n"
        f"Missing slots to extract: {json.dumps(missing_slots)}\n\n"
        f"Already confirmed slots: {json.dumps(confirmed_slots, ensure_ascii=False)}\n\n"
        f"Recent conversation history:\n{history_summary}\n\n"
        f"Current user input:\n{user_input}\n\n"
        "Return ONLY valid JSON with this exact structure:\n"
        "{\n"
        '  "slot_name": {"value": <value_or_null>, "status": "confirmed" | "unknown" | "updated"}\n'
        "}\n\n"
        "Rules:\n"
        "1. Include all missing slots.\n"
        "2. Use null if the value is not available.\n"
        "3. Use status='confirmed' when the user clearly provides the value now.\n"
        "4. Use status='updated' only if the user is explicitly changing a previously known value.\n"
        "5. Use status='unknown' when no value is available.\n"
        "6. Do not include explanatory text outside the JSON."
    )

    return [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt}
    ]


def normalize_slot_filling_output(
    raw_output: Dict[str, Any],
    missing_slots: List[str]
) -> Dict[str, Dict[str, Any]]:
    """
    Normalizes model output so every missing slot is present.
    """
    normalized = {}

    for slot in missing_slots:
        slot_data = raw_output.get(slot)

        if isinstance(slot_data, dict):
            value = slot_data.get("value")
            status = slot_data.get("status", "unknown")
        else:
            value = None
            status = "unknown"

        if value == "null":
            value = None

        normalized[slot] = {
            "value": value,
            "status": status if status in {"confirmed", "updated", "unknown"} else "unknown"
        }

    return normalized


def slot_filling_for_node(
    user_input: str,
    missing_slots: List[str],
    current_node: Dict[str, Any],
    state: Dict[str, Any],
    model: Optional[str] = None
) -> Dict[str, Dict[str, Any]]:
    """
    DALIA slot filling:
    - focuses only on missing slots
    - uses structured history and confirmed slots
    - returns normalized structured data
    """
    configure_openai()

    if not missing_slots:
        return {}

    messages = build_slot_filling_messages(
        user_input=user_input,
        missing_slots=missing_slots,
        current_node=current_node,
        state=state
    )

    response = openai.chat.completions.create(
        model=model or os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        messages=messages,
        temperature=0,
        max_tokens=300,
        top_p=1
    )

    raw_text = response.choices[0].message.content
    parsed = safe_json_loads(raw_text)
    normalized = normalize_slot_filling_output(parsed, missing_slots)

    return normalized