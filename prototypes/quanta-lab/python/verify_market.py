"""Fixture checks for the public spot adapter and offline market reader."""

import hashlib
import io
import tempfile
import unittest
import zipfile
from datetime import date
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

from market_data import (
    FIRST_DAY,
    MINUTE,
    acquire,
    download,
    market_window,
    normalize,
    utc_ms,
)
from storage_probe import Store

DAY = utc_ms(FIRST_DAY)


def sample(index, close="100.25"):
    start = (DAY + index * MINUTE) * 1_000
    return f"{start},100,101,99,{close},2.125,{start + 59_999_999},0,0,0,0,0"


def archive(day, lines):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as output:
        output.writestr(f"BTCUSDT-1m-{day}.csv", "\n".join(lines))
    return buffer.getvalue()


class SpotChecks(unittest.TestCase):
    def test_normalization_filters_incomplete_deduplicates_and_keeps_utc(self):
        rows, duplicates = normalize(
            FIRST_DAY,
            archive(FIRST_DAY, [sample(2), sample(1), sample(0), sample(0)]),
            DAY + 2 * MINUTE,
        )
        self.assertEqual(duplicates, 1)
        self.assertEqual([row[0] for row in rows], [DAY, DAY + MINUTE])
        self.assertEqual(
            rows[0][1:],
            (
                DAY + MINUTE,
                10_000_000_000,
                10_100_000_000,
                9_900_000_000,
                10_025_000_000,
                212_500_000,
            ),
        )

    def test_rejects_gaps_conflicting_duplicates_bad_ohlc_and_bad_zip(self):
        for lines, message in [
            ([sample(1)], "gap"),
            ([sample(0), sample(0, "100.26"), sample(1)], "conflict"),
            ([sample(0, "500"), sample(1)], "OHLC"),
        ]:
            with (
                self.subTest(message=message),
                self.assertRaisesRegex(ValueError, message),
            ):
                normalize(FIRST_DAY, archive(FIRST_DAY, lines), DAY + 2 * MINUTE)
        with self.assertRaises(ValueError):
            normalize(FIRST_DAY, b"invalid zip", DAY + MINUTE)

    def test_retries_rate_limit_and_server_error_with_bounded_delays(self):
        reply = io.BytesIO(b"ok")
        with (
            patch(
                "market_data.urlopen",
                side_effect=[
                    HTTPError("url", 429, "", {"Retry-After": "2"}, None),
                    HTTPError("url", 503, "", {}, None),
                    reply,
                ],
            ) as request,
            patch("market_data.time.sleep") as sleep,
        ):
            self.assertEqual(download("https://example.test"), b"ok")
            self.assertEqual(request.call_count, 3)
            self.assertEqual([args[0] for args, _ in sleep.call_args_list], [2, 2])
        with (
            patch(
                "market_data.urlopen",
                side_effect=HTTPError("url", 429, "", {"Retry-After": "60"}, None),
            ) as request,
            self.assertRaisesRegex(ValueError, "retry"),
        ):
            download("https://example.test")
        self.assertEqual(request.call_count, 1)
        with (
            patch(
                "market_data.urlopen", side_effect=HTTPError("url", 503, "", {}, None)
            ) as request,
            patch("market_data.time.sleep"),
            self.assertRaisesRegex(ValueError, "download"),
        ):
            download("https://example.test")
        self.assertEqual(request.call_count, 3)

    def test_incremental_publish_preserves_old_id_and_checks_payload(self):
        second = date(2025, 1, 2)
        fetched = []
        damage = False

        def fetch(url):
            day = FIRST_DAY if str(FIRST_DAY) in url else second
            offset = 0 if day == FIRST_DAY else 1_440
            payload = archive(day, [sample(offset + index) for index in range(1_440)])
            if url.endswith(".CHECKSUM"):
                return f"{hashlib.sha256(payload).hexdigest()}  {url.rsplit('/', 1)[1][:-9]}\n".encode()
            fetched.append(day)
            return payload + b"damage" if damage else payload

        with (
            tempfile.TemporaryDirectory() as path,
            patch("market_data.download", fetch),
        ):
            root = Path(path)
            first = acquire(root, FIRST_DAY)
            damage = True
            with self.assertRaisesRegex(ValueError, "checksum"):
                acquire(root, second)
            self.assertEqual(market_window(root)["id"], first["id"])
            damage = False
            latest = acquire(root, second)
            self.assertNotEqual(first["id"], latest["id"])
            self.assertEqual(acquire(root, second)["id"], latest["id"])
            self.assertEqual(fetched, [FIRST_DAY, second, second])
            with Store(root) as writer:
                writer.db.execute("BEGIN IMMEDIATE")
                self.assertEqual(market_window(root)["id"], latest["id"])

            self.assertEqual(
                (market_window(root)["count"], market_window(root, 880)["end"]),
                (2_880, 880),
            )
            self.assertEqual(
                market_window(root, dataset_id=first["id"])["count"], 1_440
            )


if __name__ == "__main__":
    unittest.main()
