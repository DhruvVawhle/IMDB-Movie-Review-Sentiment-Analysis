"""Unit tests for Groq & OpenRouter contextual NLP analysis service."""

import json
import unittest
from unittest.mock import MagicMock, patch

from services.llm_context_service import (
    _LIVE_LLM_CACHE,
    _extract_json_from_llm,
    analyze_movie_context,
    analyze_movie_context_cached,
)


class TestLLMContextService(unittest.TestCase):
    def test_extract_json_strips_think_and_fences(self):
        raw = '<think>Considering {"a": 1} internally.</think>\n```json\n{"summary": "Great film.", "tone": "Warm"}\n```'
        parsed = _extract_json_from_llm(raw)
        self.assertIsNotNone(parsed)
        self.assertEqual(parsed["summary"], "Great film.")
        self.assertEqual(parsed["tone"], "Warm")

    @patch("services.llm_context_service.requests.post")
    @patch("services.llm_context_service.get_openrouter_api_key", return_value=None)
    @patch("services.llm_context_service.get_groq_api_key", return_value="gsk_test_dummy")
    def test_analyze_movie_context_uses_groq_first(self, _mock_groq_key, _mock_or_key, mock_post):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "choices": [
                {
                    "message": {
                        "content": json.dumps({
                            "summary": "A sharp thriller.",
                            "aspects": [{"aspect": "Direction & Craft", "sentiment": "Positive", "detail": "Tight pacing"}],
                            "tone": "Analytical",
                            "nuance": "Strong lead performance.",
                            "verdict": "Recommended",
                        })
                    }
                }
            ]
        }
        mock_post.return_value = mock_resp

        result = analyze_movie_context("Tight pacing and gripping direction.", movie_title="Test Film")
        self.assertFalse(result["is_fallback"])
        self.assertIn("Groq AI", result["engine"])
        self.assertEqual(result["summary"], "A sharp thriller.")
        self.assertIn("api.groq.com", mock_post.call_args[0][0])

    @patch("services.llm_context_service.analyze_movie_context")
    def test_cached_wrapper_skips_caching_fallbacks(self, mock_analyze):
        _LIVE_LLM_CACHE.clear()
        mock_analyze.side_effect = [
            {"summary": "Fallback", "is_fallback": True, "engine": "Local NLP Engine"},
            {"summary": "Live Groq", "is_fallback": False, "engine": "Groq AI (openai/gpt-oss-20b)"},
        ]
        first = analyze_movie_context_cached("Great film!", movie_title="T2")
        second = analyze_movie_context_cached("Great film!", movie_title="T2")
        third = analyze_movie_context_cached("Great film!", movie_title="T2")
        self.assertTrue(first["is_fallback"])
        self.assertFalse(second["is_fallback"])
        self.assertEqual(third["summary"], "Live Groq")
        self.assertEqual(mock_analyze.call_count, 2)


if __name__ == "__main__":
    unittest.main()
