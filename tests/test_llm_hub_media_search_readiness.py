import unittest
from unittest.mock import patch

from engine import llm_hub


class AgentMediaSearchReadinessTests(unittest.TestCase):
    def test_search_stock_media_uses_provider_fallback_without_forcing_ytdlp_update(self):
        items = [{
            "id": "commons-1",
            "provider": "wikimedia",
            "type": "video",
            "title": "Commons clip",
            "credit": "Commons creator",
            "source": "https://commons.wikimedia.org/wiki/File:Commons_clip.webm",
            "sourcePageUrl": "https://commons.wikimedia.org/wiki/File:Commons_clip.webm",
        }]
        with patch("engine.media_fetcher.search_media", return_value=items) as search, \
             patch.object(llm_hub, "_ensure_agent_ytdlp_ready") as ensure_ytdlp, \
             patch.object(llm_hub, "_emit_step"):
            response = llm_hub._execute_tool(
                "search_stock_media",
                {"query": "nature footage", "media_type": "video", "limit": 1},
            )

        search.assert_called_once_with("nature footage", "video", 1)
        ensure_ytdlp.assert_not_called()
        self.assertIn("Commons creator", response)
        self.assertIn("commons.wikimedia.org", response)


if __name__ == "__main__":
    unittest.main()
