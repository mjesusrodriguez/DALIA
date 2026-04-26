import openai
from orchestrator.config import configure_openai


def generate_question_for_discriminative_slot(slot: str, domain: str, current_node: dict = None) -> str:
    configure_openai()

    intent = current_node.get("intent", "") if current_node else ""

    messages = [
        {
            "role": "system",
            "content": (
                "You generate short, natural questions for task-oriented dialogue systems. "
                "The question must help disambiguate between candidate services."
            )
        },
        {
            "role": "user",
            "content": (
                f"Domain: {domain}\n"
                f"Intent: {intent}\n"
                f"Discriminative slot: {slot}\n\n"
                "Generate one short and natural question to ask the user for this information. "
                "Do not include greetings. "
                "Do not include explanations. "
                "Return only the question."
            )
        }
    ]

    response = openai.chat.completions.create(
        model="gpt-4o-mini",
        messages=messages,
        temperature=0,
        max_tokens=64,
        top_p=1
    )

    return response.choices[0].message.content.strip().replace('"', '').replace("'", "")