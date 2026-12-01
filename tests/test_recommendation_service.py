"""Unit tests for content-based item-to-item movie recommendation service."""

import unittest

from services.recommendation_service import get_content_based_recommendations


class TestRecommendationService(unittest.TestCase):
    def test_ranks_thematically_similar_movie_highest(self):
        target = {
            "id": 27205,
            "title": "Inception",
            "genres": ["Action", "Science Fiction", "Thriller"],
            "overview": "A thief steals corporate secrets through dream-sharing subconscious heist technology.",
            "origin_label": "Hollywood",
            "audience_score": 8.4,
        }
        pool = [
            {
                "id": 1,
                "title": "Tenet",
                "genres": ["Action", "Science Fiction", "Thriller"],
                "overview": "An agent uses time inversion technology in an espionage heist to prevent global disaster.",
                "origin_label": "Hollywood",
                "audience_score": 7.2,
            },
            {
                "id": 2,
                "title": "The Notebook",
                "genres": ["Romance", "Drama"],
                "overview": "A young couple falls in love during the summer of 1940 in South Carolina.",
                "origin_label": "Hollywood",
                "audience_score": 7.9,
            },
            target,
        ]
        recs = get_content_based_recommendations(target, candidate_pool=pool, api_key=None, limit=5)
        self.assertEqual(len(recs), 2)
        self.assertEqual(recs[0]["title"], "Tenet")
        self.assertGreater(recs[0]["similarity_pct"], recs[1]["similarity_pct"])
        self.assertIn("Action", recs[0]["match_reason"])


if __name__ == "__main__":
    unittest.main()
