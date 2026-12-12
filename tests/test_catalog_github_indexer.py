import unittest

from scripts.catalog_github_indexer import (
    MAX_AUDIO_BYTES,
    WorkerError,
    _validate_bot_token,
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



class FakeSession:
    def __init__(self, response=None, error=None):
        self.response = response
        self.error = error

    def get(self, url, timeout):
        if self.error:
            raise self.error
        return self.response


class FakeJsonResponse(FakeResponse):
    def __init__(self, status_code, payload):
        super().__init__([])
        self.status_code = status_code
        self.payload = payload
        self.closed = False

    def json(self):
        return self.payload

    def close(self):
        self.closed = True


class GitHubCatalogWorkerTests(unittest.TestCase):
    def test_accepts_valid_bot_token(self):
        response = FakeJsonResponse(200, {"ok": True, "result": {"is_bot": True}})
        _validate_bot_token(FakeSession(response), "token")
        self.assertTrue(response.closed)

    def test_rejects_invalid_bot_token_before_claiming_jobs(self):
        response = FakeJsonResponse(404, {"ok": False})
        with self.assertRaises(WorkerError) as raised:
            _validate_bot_token(FakeSession(response), "token")
        self.assertEqual(raised.exception.code, "TELEGRAM_BOT_TOKEN_REJECTED")
        self.assertTrue(response.closed)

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
