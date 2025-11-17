import os
from dotenv import load_dotenv

def load_settings():
    load_dotenv()
    return {
        "openai_api_key": os.getenv("OPENAI_API_KEY", ""),
        "smtp_host": os.getenv("SMTP_HOST", "smtp.gmail.com"),
        "smtp_port": int(os.getenv("SMTP_PORT", "587")),
        "smtp_user": os.getenv("SMTP_USER", ""),
        "smtp_pass": os.getenv("SMTP_PASS", ""),
        "smtp_from": os.getenv("SMTP_FROM", ""),
        "sheets_webhook_url": os.getenv("SHEETS_WEBHOOK_URL", "")
    }
