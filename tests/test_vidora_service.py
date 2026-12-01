"""Unit tests for Vidora streaming embed URL builder."""

import unittest
from urllib.parse import parse_qs, urlparse

from services.vidora_service import (
    build_vidora_anime_url,
    build_vidora_movie_url,
    build_vidora_tv_url,
)


class TestVidoraService(unittest.TestCase):
    def test_movie_url_basic(self):
        url = build_vidora_movie_url(786892)
        self.assertEqual(url, "https://vidora.ac/movie/786892")

    def test_movie_url_with_customization(self):
        url = build_vidora_movie_url(
            786892,
            primary_color="#D29922",
            secondary_color="#1F242C",
            icon_color="#F0F6FC",
            title=True,
            poster=True,
            autoplay=False,
            start_at=60,
            sub_file="https://example.com/subtitles.vtt",
            sub_label="English",
            fallback_url="https://example.com/fallback",
        )
        parsed = urlparse(url)
        qs = parse_qs(parsed.query)
        self.assertEqual(parsed.path, "/movie/786892")
        self.assertEqual(qs["primaryColor"], ["D29922"])
        self.assertEqual(qs["secondaryColor"], ["1F242C"])
        self.assertEqual(qs["iconColor"], ["F0F6FC"])
        self.assertEqual(qs["title"], ["true"])
        self.assertEqual(qs["poster"], ["true"])
        self.assertEqual(qs["autoplay"], ["false"])
        self.assertEqual(qs["startAt"], ["60"])
        self.assertEqual(qs["sub_file"], ["https://example.com/subtitles.vtt"])
        self.assertEqual(qs["sub_label"], ["English"])
        self.assertEqual(qs["fallback_url"], ["https://example.com/fallback"])

    def test_tv_url_and_next_button(self):
        url = build_vidora_tv_url(94997, 1, 1, next_button=True, autoplay=False)
        parsed = urlparse(url)
        qs = parse_qs(parsed.query)
        self.assertEqual(parsed.path, "/tv/94997/1/1")
        self.assertEqual(qs["nextbutton"], ["true"])
        self.assertEqual(qs["autoplay"], ["false"])

    def test_anime_url_with_fallback(self):
        url = build_vidora_anime_url(5, 1, "dub", fallback=True)
        parsed = urlparse(url)
        qs = parse_qs(parsed.query)
        self.assertEqual(parsed.path, "/anime/5/1/dub")
        self.assertEqual(qs["fallback"], ["true"])

    def test_validation_errors(self):
        with self.assertRaises(ValueError):
            build_vidora_movie_url("")
        with self.assertRaises(ValueError):
            build_vidora_tv_url("94997", "", 1)
        with self.assertRaises(ValueError):
            build_vidora_anime_url(5, 1, "raw")
        with self.assertRaises(ValueError):
            build_vidora_movie_url("../admin?x=1")
        with self.assertRaises(ValueError):
            build_vidora_movie_url(786892, fallback_url="javascript:alert(1)")
        with self.assertRaises(ValueError):
            build_vidora_movie_url(786892, sub_file="data:text/html,<script>")
        with self.assertRaises(ValueError):
            build_vidora_movie_url(786892, primary_color="red;onclick=alert(1)")


if __name__ == "__main__":
    unittest.main()
