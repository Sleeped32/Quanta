from hashlib import sha256
import unittest

from quanta_research.studio_bridge import respond


class StudioSourceTests(unittest.TestCase):
    def test_checks_syntax_and_hashes_editor_bytes_without_execution(self):
        source = "# €\nraise RuntimeError('would execute')\n"
        response = respond({"op": "validate_source", "source": source})
        self.assertEqual(response["source_sha256"], sha256(source.encode()).hexdigest())
        self.assertEqual(len(response["dependencies_sha256"]), 64)

    def test_returns_source_range_for_syntax_errors(self):
        response = respond({"op": "validate_source", "source": "def on_close(context):\n    return (\n"})
        self.assertEqual(response["line"], 2)
        self.assertGreaterEqual(response["column"], 1)
        self.assertTrue(response["error"])
        self.assertNotIn("source_sha256", response)

    def test_rejects_non_text_empty_and_oversized_source(self):
        for source in (None, "   ", "é" * 32769, "\ud800"):
            with self.subTest(source_type=type(source)):
                self.assertIn("error", respond({"op": "validate_source", "source": source}))
