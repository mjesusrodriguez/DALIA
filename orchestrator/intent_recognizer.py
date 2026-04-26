import json
import openai
from typing import List

from .config import configure_openai
from db.mongo import MongoDB

db = MongoDB()


def getIntents(domain: str) -> List[str]:
    print("[DEBUG] domain recibido en getIntents():", repr(domain))

    intents_collection = db.get_collection(domain, 'intents')

    print("[DEBUG] DB:", db.client.list_database_names())
    print("[DEBUG] Collections in domain:", db.client[domain].list_collection_names())

    intents_cursor = intents_collection.find({}, {'intent': 1})
    intents_list = [doc['intent'] for doc in intents_cursor if 'intent' in doc]

    print("[DEBUG] Intents list:", intents_list)

    return intents_list


def recognize_intents(user_input: str, domain: str) -> List[str]:
    configure_openai()

    intent_array = getIntents(domain)
    intents = ', '.join(intent_array)

    messages = [
        {
            "role": "system",
            "content": (
                f"You are an intent classifier for the '{domain}' domain. "
                "You must return ONLY intents that appear EXACTLY in the provided list. "
                "Do not invent new labels. "
                "If the user uses synonyms, paraphrases, or equivalent wording, "
                "map them to the closest intent from the provided list."
            )
        },
        {
            "role": "user",
            "content": (
                f"Available intents: {intents}\n\n"
                f"User input: '{user_input}'\n\n"
                "Instructions:\n"
                "1. Return all relevant intents from the list.\n"
                "2. Use the exact spelling from the list.\n"
                "3. If several intents apply, return all of them.\n"
                "4. If only one applies, return a list with one element.\n"
                "5. If the user uses synonyms or equivalent expressions, "
                "map them to the closest intent in the list.\n"
                "6. Example: 'reserve a restaurant' should map to 'BookRestaurant'.\n"
                "7. Return ONLY valid JSON in this format:\n"
                '{ "intents": ["Intent1", "Intent2"] }'
            )
        }
    ]

    response = openai.chat.completions.create(
        model="gpt-4o-mini",
        messages=messages,
        temperature=0,
        max_tokens=128,
        top_p=1
    )

    generated_text = response.choices[0].message.content
    print("[DEBUG] Raw intent classifier response:", generated_text)

    try:
        data = json.loads(generated_text)
        detected_intents = data.get("intents", [])

        if isinstance(detected_intents, str):
            detected_intents = [detected_intents]

        valid_intents = [intent for intent in detected_intents if intent in intent_array]
        return valid_intents

    except json.JSONDecodeError:
        print("[ERROR] Error al decodificar JSON en recognize_intents")
        return []