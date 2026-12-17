import unittest

from backend.youtube_channels import (
    channel_resource_to_collection_item,
    parse_youtube_channel_reference,
    playlist_items_to_videos,
    youtube_video_resource_to_item,
)


class YouTubeChannelReferenceTests(unittest.TestCase):
    def test_parse_channel_id_and_canonical_url(self):
        channel_id = "UC" + "a" * 22
        result = parse_youtube_channel_reference(
            "https://www.youtube.com/channel/" + channel_id + "/videos"
        )
        self.assertEqual(result["filter"], "id")
        self.assertEqual(result["value"], channel_id)
        self.assertEqual(
            result["channel_url"],
            "https://www.youtube.com/channel/" + channel_id,
        )

    def test_parse_handle_url_and_raw_handle(self):
        for value in ("@NightcoreMix", "https://youtube.com/@NightcoreMix/videos"):
            result = parse_youtube_channel_reference(value)
            self.assertEqual(result["filter"], "forHandle")
            self.assertEqual(result["value"], "NightcoreMix")

    def test_parse_legacy_username(self):
        result = parse_youtube_channel_reference("https://www.youtube.com/user/OldChannel")
        self.assertEqual(result["filter"], "forUsername")
        self.assertEqual(result["value"], "OldChannel")

    def test_reject_video_links_and_non_youtube_hosts(self):
        self.assertIsNone(parse_youtube_channel_reference("https://youtu.be/abcdefghijk"))
        self.assertIsNone(parse_youtube_channel_reference("https://example.com/@channel"))
        self.assertIsNone(parse_youtube_channel_reference("http://youtube.com/@handle"))
        self.assertIsNone(parse_youtube_channel_reference("https://youtube.com/c/vanity"))


class YouTubeChannelPayloadTests(unittest.TestCase):
    def test_channel_resource_is_normalized(self):
        channel_id = "UC" + "b" * 22
        result = channel_resource_to_collection_item({
            "id": channel_id,
            "snippet": {
                "title": "Nightcore",
                "description": "Mixes",
                "customUrl": "@Nightcore",
                "thumbnails": {"high": {"url": "https://yt3.ggpht.com/avatar"}},
            },
            "contentDetails": {"relatedPlaylists": {"uploads": "UU123"}},
        })
        self.assertEqual(result["channel_id"], channel_id)
        self.assertEqual(result["title"], "Nightcore")
        self.assertEqual(result["handle"], "@Nightcore")
        self.assertEqual(result["image_url"], "https://yt3.ggpht.com/avatar")
        self.assertEqual(result["uploads_playlist_id"], "UU123")

    def test_rejects_malformed_channel_resource(self):
        self.assertIsNone(channel_resource_to_collection_item({"id": "bad"}))

    def test_playlist_video_payload_is_safe_and_canonical(self):
        result = playlist_items_to_videos({
            "items": [{
                "snippet": {
                    "title": "A mix",
                    "publishedAt": "2026-01-02T03:04:05Z",
                    "channelTitle": "Nightcore",
                    "resourceId": {"videoId": "abcdefghijk"},
                    "thumbnails": {"medium": {"url": "https://i.ytimg.com/vi/abcdefghijk/mqdefault.jpg"}},
                }
            }]
        })
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["video_id"], "abcdefghijk")
        self.assertEqual(result[0]["channel_title"], "Nightcore")
        self.assertEqual(result[0]["video_url"], "https://www.youtube.com/watch?v=abcdefghijk")

    def test_rejects_missing_or_malformed_video_ids(self):
        result = playlist_items_to_videos({"items": [{"snippet": {"title": "No video"}}]})
        self.assertEqual(result, [])


    def test_video_resource_payload_is_normalized(self):
        result = youtube_video_resource_to_item({
            "id": "abcdefghijk",
            "snippet": {
                "title": "FX mix",
                "channelId": "UC" + "c" * 22,
                "channelTitle": "Mix channel",
                "publishedAt": "2026-12-17T10:00:00Z",
                "thumbnails": {"high": {"url": "https://i.ytimg.com/vi/abcdefghijk/hqdefault.jpg"}},
            },
        })
        self.assertEqual(result["video_id"], "abcdefghijk")
        self.assertEqual(result["channel_title"], "Mix channel")
        self.assertEqual(result["video_url"], "https://www.youtube.com/watch?v=abcdefghijk")

    def test_video_resource_rejects_malformed_id(self):
        self.assertIsNone(youtube_video_resource_to_item({"id": "bad"}))


if __name__ == "__main__":
    unittest.main()
