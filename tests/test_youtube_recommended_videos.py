import sqlite3
import unittest

from backend.youtube_recommended_videos import (
    create_recommended_video,
    delete_recommended_video,
    list_recommended_videos,
    normalize_video_id,
    parse_youtube_video_reference,
)


class YouTubeRecommendedVideosTests(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript("""
            CREATE TABLE youtube_recommended_videos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                video_id TEXT NOT NULL UNIQUE,
                channel_id TEXT NOT NULL,
                curator_note TEXT NOT NULL DEFAULT '',
                display_order INTEGER NOT NULL DEFAULT 0,
                visibility_status TEXT NOT NULL DEFAULT 'public',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
        """)
        self.channel_id = "UC" + "a" * 22

    def tearDown(self):
        self.conn.close()

    def test_video_url_parser_accepts_supported_youtube_links(self):
        video_id = "abcdefghijk"
        self.assertEqual(parse_youtube_video_reference(video_id), video_id)
        self.assertEqual(parse_youtube_video_reference("https://youtu.be/" + video_id), video_id)
        self.assertEqual(parse_youtube_video_reference(
            "https://www.youtube.com/watch?v=" + video_id + "&list=PL123"
        ), video_id)
        self.assertEqual(parse_youtube_video_reference(
            "https://youtube.com/shorts/" + video_id
        ), video_id)
        self.assertIsNone(parse_youtube_video_reference("https://example.com/watch?v=" + video_id))
        self.assertIsNone(parse_youtube_video_reference("https://youtube.com/channel/UC" + "a" * 22))
        self.assertIsNone(normalize_video_id("not-a-video-x"))

    def test_create_list_and_delete_recommended_video(self):
        item = create_recommended_video(
            self.conn,
            video_id="abcdefghijk",
            channel_id=self.channel_id,
            curator_note="A hand-picked mix",
            now="2026-12-17T12:00:00Z",
        )
        self.assertEqual(item["channel_id"], self.channel_id)
        self.assertEqual(item["curator_note"], "A hand-picked mix")
        self.assertEqual(item["display_order"], 0)
        second = create_recommended_video(
            self.conn,
            video_id="lmnopqrstuv",
            channel_id=self.channel_id,
            now="2026-12-17T13:00:00Z",
        )
        self.assertEqual(second["display_order"], 1)
        self.assertEqual([x["video_id"] for x in list_recommended_videos(self.conn)],
                         ["abcdefghijk", "lmnopqrstuv"])
        self.assertTrue(delete_recommended_video(self.conn, "abcdefghijk"))
        self.assertFalse(delete_recommended_video(self.conn, "abcdefghijk"))
        self.assertEqual([x["video_id"] for x in list_recommended_videos(self.conn)],
                         ["lmnopqrstuv"])

    def test_reject_invalid_channel_or_video_id(self):
        with self.assertRaises(ValueError):
            create_recommended_video(
                self.conn, video_id="bad", channel_id=self.channel_id,
                now="2026-12-17T12:00:00Z"
            )
        with self.assertRaises(ValueError):
            create_recommended_video(
                self.conn, video_id="abcdefghijk", channel_id="bad",
                now="2026-12-17T12:00:00Z"
            )


class YouTubeRateLimitScopeTests(unittest.TestCase):
    def test_all_youtube_rate_limit_scopes_are_declared(self):
        import ast
        from pathlib import Path

        app_path = Path(__file__).resolve().parents[1] / "app.py"
        tree = ast.parse(app_path.read_text(encoding="utf-8"))

        declared = set()
        referenced = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name) and target.id == "_YOUTUBE_USER_RATE_LIMITS":
                        if isinstance(node.value, ast.Dict):
                            declared = {
                                key.value for key in node.value.keys
                                if isinstance(key, ast.Constant) and isinstance(key.value, str)
                            }
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                if node.func.id == "_consume_youtube_user_rate_limit" and node.args:
                    scope = node.args[0]
                    if isinstance(scope, ast.Constant) and isinstance(scope.value, str):
                        referenced.add(scope.value)
            if isinstance(node, ast.FunctionDef) and node.name == "_youtube_channel_upload_page":
                arguments = node.args.args
                defaults = node.args.defaults
                offset = len(arguments) - len(defaults)
                for index, argument in enumerate(arguments):
                    if argument.arg == "rate_limit_scope" and index >= offset:
                        default = defaults[index - offset]
                        if isinstance(default, ast.Constant) and isinstance(default.value, str):
                            referenced.add(default.value)

        self.assertTrue(referenced)
        self.assertEqual(referenced - declared, set())


if __name__ == "__main__":
    unittest.main()
