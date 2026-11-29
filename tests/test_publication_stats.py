import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.error import HTTPError

from scripts import sync_publication_stats as stats


def record(paper_id, paper_type, status):
    return {"id": paper_id, "type": paper_type, "status": status, "year": 2026}


class PublicationStatsTest(unittest.TestCase):
    def setUp(self):
        self.catalog = [
            record(1, "Conference", "Accepted"),
            record(2, "Journal", "Published"),
            record(3, "Preprint", "Under Review"),
            record(4, "Preprint", "Preprint"),
            record(5, "Preprint", "Preprint / Under Review"),
        ]

    def test_website_policy_and_new_paper(self):
        expected = {"total": 2, "conference": 1, "journal": 1, "under_review_or_preprints": 3}
        self.assertEqual(stats.summarize(self.catalog), expected)
        self.catalog.append(record(6, "Conference", "Published"))
        self.assertEqual(stats.summarize(self.catalog), {**expected, "total": 3, "conference": 2})

    def test_rejects_duplicate_ids_and_bad_schema(self):
        for case in (
            [],
            {"papers": self.catalog},
            [None],
            self.catalog + self.catalog[:1],
            [{**self.catalog[0], "year": "2026"}],
            [{**self.catalog[0], "id": True}],
            [{**self.catalog[0], "status": ""}],
            [{**self.catalog[0], "type": "Other"}],
        ):
            with self.subTest(case=case), self.assertRaises(ValueError):
                stats.summarize(case)

    def test_refresh_and_unchanged_snapshot(self):
        with TemporaryDirectory() as directory:
            output = Path(directory) / "publication-stats.js"
            output.write_text('var stats = {"preprint": 1};\n', encoding="utf-8")
            with patch.object(stats, "OUTPUT", output), patch.object(stats, "fetch_catalog", return_value=self.catalog):
                with redirect_stdout(io.StringIO()):
                    self.assertEqual(stats.main(), 0)
                    first = output.read_bytes()
                    snapshot = stats.read_snapshot(output)
                    self.assertEqual(snapshot["schema_version"], 2)
                    self.assertEqual(snapshot["source"], stats.SOURCE)
                    self.assertEqual(snapshot["under_review_or_preprints"], 3)
                    self.assertNotIn("preprint", snapshot)
                    with patch.object(stats, "NamedTemporaryFile") as temporary:
                        self.assertEqual(stats.main(), 0)
                        temporary.assert_not_called()
                    self.assertEqual(output.read_bytes(), first)
                    self.catalog.append(record(6, "Journal", "Accepted"))
                    self.assertEqual(stats.main(), 0)
                    self.assertEqual(stats.read_snapshot(output)["total"], 3)

    def test_valid_http_json_response(self):
        response = io.BytesIO(json.dumps(self.catalog).encode())
        response.status = 200
        response.geturl = lambda: stats.SOURCE
        with patch.object(stats, "urlopen", return_value=response) as request:
            self.assertEqual(stats.fetch_catalog(), self.catalog)
            self.assertEqual(request.call_args.args[0].full_url, stats.SOURCE)

    def test_failed_fetch_and_validation_preserve_previous_output(self):
        with TemporaryDirectory() as directory:
            output = Path(directory) / "publication-stats.js"
            previous = b'var stats = {"total": 1};\n'
            output.write_bytes(previous)
            for raw in (b"{", b"[]"):
                response = io.BytesIO(raw)
                response.status = 200
                response.geturl = lambda: stats.SOURCE
                with self.subTest(raw=raw), patch.object(stats, "OUTPUT", output):
                    with patch.object(stats, "urlopen", return_value=response), redirect_stderr(io.StringIO()):
                        self.assertEqual(stats.main(), 1)
                    self.assertEqual(output.read_bytes(), previous)
            failure = HTTPError(stats.SOURCE, 503, "unavailable", {}, None)
            with patch.object(stats, "OUTPUT", output), patch.object(stats, "urlopen", side_effect=failure):
                with redirect_stderr(io.StringIO()):
                    self.assertEqual(stats.main(), 1)
                self.assertEqual(output.read_bytes(), previous)
