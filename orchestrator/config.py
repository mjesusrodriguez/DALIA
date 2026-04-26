import os
from dotenv import load_dotenv

def configure_openai():
    load_dotenv()  # 👈 carga el .env

    api_key = os.getenv("OPENAI_API_KEY")

    if not api_key:
        raise ValueError(
            "La variable de entorno OPENAI_API_KEY no está definida. "
            "Por favor, defínela en el archivo .env"
        )