import sys
import types
import unittest
from unittest.mock import Mock, patch

from pydantic import SecretStr

from app.core.config import get_settings
from app.llm.llm_service import GroqLLMService
from app.services.errors import AppServiceError


class GroqLLMServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.settings = get_settings()
        self.old_key = self.settings.groq_api_key
        self.old_model = self.settings.groq_model
        self.settings.groq_api_key = SecretStr("test-key")
        self.settings.groq_model = "openai/gpt-oss-120b"

    def tearDown(self) -> None:
        self.settings.groq_api_key = self.old_key
        self.settings.groq_model = self.old_model

    def test_request_contains_question_claim_context_and_retrieved_evidence(self) -> None:
        response = types.SimpleNamespace(
            choices=[types.SimpleNamespace(message=types.SimpleNamespace(content="Evidence-based report"))]
        )
        create = Mock(return_value=response)
        client = types.SimpleNamespace(chat=types.SimpleNamespace(completions=types.SimpleNamespace(create=create)))
        groq_module = types.ModuleType("groq")
        groq_module.Groq = Mock(return_value=client)

        with patch.dict(sys.modules, {"groq": groq_module}):
            answer = GroqLLMService().generate_recommendation(
                "Review the claim",
                [{"source": "policy.pdf", "page": 3, "text": "Policy clause evidence"}],
                {"claim_id": 42, "weather_context": {"status": "available"}},
            )

        self.assertEqual(answer, "Evidence-based report")
        call = create.call_args.kwargs
        self.assertEqual(call["model"], "openai/gpt-oss-120b")
        prompt = call["messages"][1]["content"]
        self.assertIn("Review the claim", prompt)
        self.assertIn("Policy clause evidence", prompt)
        self.assertIn("weather_context", prompt)
        self.assertIn("Do not invent", call["messages"][0]["content"])

    def test_missing_key_has_actionable_error(self) -> None:
        self.settings.groq_api_key = None
        with self.assertRaisesRegex(AppServiceError, "GROQ_API_KEY"):
            GroqLLMService().generate_recommendation("Review", [{"text": "evidence"}])


if __name__ == "__main__":
    unittest.main()
