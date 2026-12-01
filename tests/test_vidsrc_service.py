"""Unit tests for VidSrc streaming embed URL builder and info/latest helpers."""

import unittest
from unittest.mock import MagicMock, patch
from urllib.parse import parse_qs, urlparse

from services.vidsrc_service import (
    build_vidsrc_movie_url,
    build_vidsrc_tv_url,
    fetch_vidsrc_info,
    fetch_vidsrc_latest,
)


class TestVidsrcService(unittest.TestCase):
    def test_movie_url_defaults_english_subtitles(self):
        url = build_vidsrc_movie_url("tt1300854")
        parsed = urlparse(url)
        qs = parse_qs(parsed.query)
        self.assertEqual(parsed.path, "/embed/movie/tt1300854")
        self.assertEqual(qs["ds_lang"], ["en"])

    def test_movie_url_with_full_options(self):
        url = build_vidsrc_movie_url(
            68721,
            autoplay=True,
            start_at=300,
            ds_lang="en,fr,de",
            sub_url="https://example.com/subs/en.vtt",
            sub_label="English",
            sub_lang="en",
        )
        parsed = urlparse(url)
        qs = parse_qs(parsed.query)
        self.assertEqual(parsed.path, "/embed/movie/68721")
        self.assertEqual(qs["autoplay"], ["1"])
        self.assertEqual(qs["startAt"], ["300"])
        self.assertEqual(qs["ds_lang"], ["en,fr,de"])
        self.assertEqual(qs["sub_url"], ["https://example.com/subs/en.vtt"])
        self.assertEqual(qs["sub_label"], ["English"])
        self.assertEqual(qs["sub_lang"], ["en"])

    def test_tv_url_episode_and_picker_modes(self):
        ep_url = build_vidsrc_tv_url(1399, 1, 2, autonext=True, ds_lang="en")
        parsed_ep = urlparse(ep_url)
        self.assertEqual(parsed_ep.path, "/embed/tv/1399/1/2")
        self.assertEqual(parse_qs(parsed_ep.query)["autonext"], ["1"])

        picker_url = build_vidsrc_tv_url("tt0944947", autonext=True, ds_lang=None)
        parsed_pk = urlparse(picker_url)
        self.assertEqual(parsed_pk.path, "/embed/tv/tt0944947")
        self.assertEqual(parse_qs(parsed_pk.query)["autonext"], ["1"])
        self.assertNotIn("ds_lang", parse_qs(parsed_pk.query))

    def test_validation_errors(self):
        with self.assertRaises(ValueError):
            build_vidsrc_movie_url("")
        with self.assertRaises(ValueError):
            build_vidsrc_tv_url(1399, season=1, episode=None)
        with self.assertRaises(ValueError):
            build_vidsrc_movie_url(68721, sub_url="http://insecure.example.com/sub.vtt")
        with self.assertRaises(ValueError):
            build_vidsrc_movie_url("../secret?a=1")
        with self.assertRaises(ValueError):
            build_vidsrc_tv_url(1399, season="1/../../x", episode=1)

    @patch("services.vidsrc_service.requests.get")
    def test_fetch_vidsrc_info_and_latest(self, mock_get):
        fetch_vidsrc_info.clear()
        fetch_vidsrc_latest.clear()

        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"status_code": 200, "quality": "1080p", "imdb_id": "tt1300854"}
        mock_get.return_value = mock_resp

        info = fetch_vidsrc_info("movie", "tt1300854")
        self.assertIsNotNone(info)
        self.assertEqual(info["quality"], "1080p")

        mock_resp.json.return_value = {"result": [{"tmdb_id": "68721", "title": "Iron Man 3"}], "pages": 10}
        latest = fetch_vidsrc_latest("movies", page=1)
        self.assertEqual(len(latest["result"]), 1)


if __name__ == "__main__":
    unittest.main()
