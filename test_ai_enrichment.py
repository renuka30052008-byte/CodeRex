import json
import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from ai_enrichment import AIAnalysisError, enrich_with_openai
from main import AnalyzeRequest, run_analysis


class OpenAIEnrichmentTests(unittest.TestCase):
    @patch("ai_enrichment.OpenAI")
    def test_returns_validated_summary_and_suggestions(self, openai):
        response = {"summary": "The client needs a booking site.", "suggestions": ["What is the launch date?"]}
        openai.return_value.chat.completions.create.return_value = SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(response)))]
        )

        result = enrich_with_openai(
            "We need a booking site for our studio.",
            [{"status": "confirmed", "category": "Deliverable", "quote": "booking site", "note": ""}],
            "test-key",
            "test-model",
        )

        self.assertEqual(result["summary"], response["summary"])
        self.assertEqual(result["suggestions"], response["suggestions"])
        openai.assert_called_once_with(api_key="test-key", timeout=30.0, max_retries=1)

    @patch("ai_enrichment.OpenAI")
    def test_rejects_malformed_suggestions(self, openai):
        response = {"summary": "A summary.", "suggestions": "not a list"}
        openai.return_value.chat.completions.create.return_value = SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(response)))]
        )

        with self.assertRaises(AIAnalysisError):
            enrich_with_openai("A sufficiently long request.", [], "test-key", "test-model")


class AnalysisEndpointTests(unittest.TestCase):
    def test_uses_local_rules_without_an_api_key(self):
        with patch.dict(os.environ, {"OPENAI_API_KEY": ""}):
            result = run_analysis(AnalyzeRequest(text="We need a website for our local community center."))

        self.assertFalse(result["ai"]["enabled"])
        self.assertTrue(result["findings"])

    def test_adds_openai_enrichment_when_configured(self):
        expected = {"summary": "A community center website.", "suggestions": ["Who is the audience?"]}
        with patch.dict(os.environ, {"OPENAI_API_KEY": "test-key", "OPENAI_MODEL": "test-model"}):
            with patch("main.enrich_with_openai", return_value=expected) as enrich:
                result = run_analysis(AnalyzeRequest(text="We need a website for our local community center."))

        self.assertTrue(result["ai"]["enabled"])
        self.assertEqual(result["ai"]["model"], "test-model")
        self.assertEqual(result["ai"]["summary"], expected["summary"])
        enrich.assert_called_once()


if __name__ == "__main__":
    unittest.main()
