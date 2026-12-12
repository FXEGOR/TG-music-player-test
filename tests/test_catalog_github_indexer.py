import unittest

from scripts.catalog_github_indexer import (
    MAX_AUDIO_BYTES,
    WorkerError,
    read_limited_response,
)


class FakeResponse:
    def __init__(self, chunks, content_length=None):
        self.headers = {}
        if content_length is not None:
            self.headers["Content-Length"] = str(content_length)
        self._chunks = chunks

    def iter_content(self, chunk_size):
        yield from self._chunks


class GitHubCatalogWorkerTests(unittest.TestCase):
    def test_reads_streamed_bytes_under_limit(self):
        response = FakeResponse([b"abc", b"", b"def"], content_length=6)
        self.assertEqual(read_limited_response(response), b"abcdef")

    def test_rejects_content_length_over_limit_before_reading(self):
        response = FakeResponse([], content_length=MAX_AUDIO_BYTES + 1)
        with self.assertRaises(WorkerError) as raised:
            read_limited_response(response)
        self.assertEqual(raised.exception.code, "TELEGRAM_FILE_TOO_LARGE")

    def test_rejects_stream_that_crosses_limit(self):
        response = FakeResponse([b"x" * (MAX_AUDIO_BYTES // 2), b"x" * (MAX_AUDIO_BYTES // 2 + 1)])
        with self.assertRaises(WorkerError) as raised:
            read_limited_response(response)
        self.assertEqual(raised.exception.code, "TELEGRAM_FILE_TOO_LARGE")

    def test_rejects_empty_response(self):
        response = FakeResponse([b"", b""])
        with self.assertRaises(WorkerError) as raised:
            read_limited_response(response)
        self.assertEqual(raised.exception.code, "TELEGRAM_DOWNLOAD_FAILED")


if __name__ == "__main__":
    unittest.main()
