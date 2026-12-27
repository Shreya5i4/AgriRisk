import sys

sys.path.insert(0, "backend")

from app.core.config import Settings
from app.llm.prompt_templates import build_recommendation_messages
from groq import Groq

settings = Settings()
key = settings.groq_api_key.get_secret_value().strip() if settings.groq_api_key else ""
messages = build_recommendation_messages(
    "Review this sample claim and cite the supplied evidence.",
    [{"source": "sample-policy.pdf", "page": 1, "text": "Example policy evidence for diagnostic use."}],
    {"claim_id": "diagnostic", "weather_context": None},
)
try:
    client = Groq(api_key=key)
    response = client.chat.completions.create(
        model=settings.groq_model,
        messages=[
            {"role": "system", "content": messages[0]["content"]},
            {"role": "user", "content": messages[1]["content"]},
        ],
        temperature=0.2,
    )
    print("request=success", "content_present=", bool(response.choices[0].message.content))
except Exception as exc:
    message = str(exc).replace(key, "[redacted]") if key else str(exc)
    print("request=failed", type(exc).__name__, "status=", getattr(exc, "status_code", None), message[:1600])
