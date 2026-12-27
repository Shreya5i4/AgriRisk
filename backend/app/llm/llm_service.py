from typing import Any

from app.core.config import get_settings
from app.llm.prompt_templates import build_recommendation_messages
from app.services.errors import AppServiceError


class GroqLLMService:
    def generate_recommendation(
        self,
        question: str,
        retrieved_chunks: list[dict[str, Any]],
        structured_context: dict[str, Any] | None = None,
    ) -> str:
        settings = get_settings()
        api_key = settings.groq_api_key.get_secret_value().strip() if settings.groq_api_key else ""
        if not api_key:
            raise AppServiceError(
                "Groq is not configured. Set GROQ_API_KEY in backend/.env, restart the backend, and retry.",
                code="llm_unavailable",
            )
        if not retrieved_chunks:
            raise AppServiceError(
                "No document evidence is available for a grounded recommendation.",
                code="evidence_unavailable",
            )

        messages = build_recommendation_messages(question, retrieved_chunks, structured_context)
        try:
            from groq import Groq

            client = Groq(api_key=api_key)
            response = client.chat.completions.create(
                model=settings.groq_model,
                messages=[
                    {"role": "system", "content": messages[0]["content"]},
                    {"role": "user", "content": messages[1]["content"]},
                ],
                temperature=0.2,
            )
            answer = response.choices[0].message.content
        except Exception as exc:
            provider_error = str(exc).lower()
            status = getattr(exc, "status_code", None) or getattr(exc, "code", None)
            body = getattr(exc, "body", None)
            error_body = body.get("error", body) if isinstance(body, dict) else None
            provider_message = error_body.get("message") if isinstance(error_body, dict) else None
            if provider_message:
                provider_message = str(provider_message).replace(api_key, "[redacted]")[:500]
            if status == 401 or "authentication" in provider_error or "invalid api key" in provider_error:
                raise AppServiceError(
                    "Groq rejected GROQ_API_KEY. Check that the key is active in Groq Console, update backend/.env, and restart the backend.",
                    code="llm_invalid_key",
                ) from exc
            if status == 429 or "rate limit" in provider_error or "quota" in provider_error:
                raise AppServiceError(
                    "The Groq API rate limit or quota was reached. Check your Groq account limits, then retry.",
                    code="llm_quota_exceeded",
                ) from exc
            if "model_decommissioned" in provider_error or "model not found" in provider_error:
                raise AppServiceError(
                    "The configured Groq model is unavailable. Check GROQ_MODEL in backend/.env and use a currently supported model.",
                    code="llm_model_unavailable",
                ) from exc
            if status == 413:
                raise AppServiceError(
                    "Groq rejected the report because its prompt is too large. Reduce the retrieved evidence or claim context, then retry.",
                    code="llm_prompt_too_large",
                ) from exc
            if status == 400 and provider_message:
                raise AppServiceError(
                    f"Groq rejected the report request: {provider_message}",
                    code="llm_invalid_request",
                ) from exc
            if status:
                detail = f"Groq returned HTTP {status}. {provider_message}" if provider_message else f"Groq returned HTTP {status}."
                raise AppServiceError(detail, code="llm_request_failed") from exc
            raise AppServiceError(
                f"The Groq request failed ({type(exc).__name__}). Check the backend log for details.",
                code="llm_request_failed",
            ) from exc
        if not answer or not answer.strip():
            raise AppServiceError("Groq returned an empty answer.", code="llm_empty_response")
        return answer.strip()
