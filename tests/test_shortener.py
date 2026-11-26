import os
import signal
import sqlite3
import string
import tempfile
import unittest

import shortener
from shortener import normalize_url, url_to_hash_to_code, link_to_short, check_code, initdb

URL_SAFE_CHARS = set(string.ascii_letters + string.digits + "-_")


class ShortenerTestCase(unittest.TestCase):
    # every test gets its own empty in-memory database; N is a module global, so restore it
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        initdb(self.db)
        self.saved_n = shortener.N

    def tearDown(self):
        shortener.N = self.saved_n
        self.db.close()

    # read the table directly so these tests don't depend on check_code's return shape
    def stored_url(self, code):
        row = self.db.execute("SELECT url FROM links WHERE code = ?", (code,)).fetchone()
        return row[0] if row else None

    def row_count(self):
        return self.db.execute("SELECT COUNT(*) FROM links").fetchone()[0]


class TestNormalizeUrl(ShortenerTestCase):
    def test_lowercases_scheme_and_host_but_not_path(self):
        self.assertEqual(normalize_url("HTTPS://Example.COM/Docs"), "https://example.com/Docs")

    def test_no_port_does_not_add_none(self):
        self.assertEqual(normalize_url("https://example.com/a"), "https://example.com/a")

    def test_keeps_query_and_fragment(self):
        self.assertEqual(normalize_url("https://a.com/p?x=1#top"), "https://a.com/p?x=1#top")

    def test_no_stray_separators_without_query_or_fragment(self):
        self.assertEqual(normalize_url("https://a.com/p"), "https://a.com/p")

    def test_empty_path_becomes_slash(self):
        self.assertEqual(normalize_url("https://a.com"), "https://a.com/")

    def test_strips_default_ports(self):
        self.assertEqual(normalize_url("http://a.com:80/"), "http://a.com/")
        self.assertEqual(normalize_url("https://a.com:443/"), "https://a.com/")

    def test_keeps_port_that_is_not_default_for_scheme(self):
        self.assertEqual(normalize_url("https://a.com:80/"), "https://a.com:80/")
        self.assertEqual(normalize_url("https://a.com:22/"), "https://a.com:22/")
        self.assertEqual(normalize_url("http://a.com:8080/"), "http://a.com:8080/")

    def test_strips_surrounding_whitespace(self):
        self.assertEqual(normalize_url("  https://a.com/x\n"), "https://a.com/x")

    # Decision: a missing scheme is rejected, not defaulted to https.
    def test_missing_scheme_is_rejected(self):
        with self.assertRaises(ValueError):
            normalize_url("example.com/x")

    def test_rejects_bad_input(self):
        bad_urls = [
            "",
            "   ",
            "javascript:alert(1)",
            "ftp://a.com/file",
            "https://",
            "https://a.com/my file",
            "https://a.com/\r\nSet-Cookie: x=1",
            "https://a.com/a\nb",
            "https://a.com/a\tb",
        ]
        for bad in bad_urls:
            with self.subTest(url=bad):
                with self.assertRaises(ValueError):
                    normalize_url(bad)


class TestUrlToHashToCode(ShortenerTestCase):
    def test_same_input_same_code(self):
        self.assertEqual(url_to_hash_to_code("https://a.com/", 0), url_to_hash_to_code("https://a.com/", 0))

    def test_code_is_n_url_safe_chars(self):
        for i in range(500):
            code = url_to_hash_to_code(f"https://a.com/{i}", 0)
            with self.subTest(code=code):
                self.assertEqual(len(code), shortener.N)
                self.assertTrue(set(code) <= URL_SAFE_CHARS)

    def test_each_counter_gives_a_different_code(self):
        codes = [url_to_hash_to_code("https://a.com/", c) for c in range(20)]
        self.assertEqual(len(set(codes)), 20)


class TestLinkToShort(ShortenerTestCase):
    def test_returns_code_and_stores_normalized_url(self):
        code = link_to_short("HTTPS://A.com/x", self.db)
        self.assertEqual(len(code), shortener.N)
        self.assertEqual(self.stored_url(code), "https://a.com/x")

    def test_same_url_twice_is_deduped(self):
        first = link_to_short("https://a.com/x", self.db)
        second = link_to_short("https://a.com/x", self.db)
        self.assertEqual(first, second)
        self.assertEqual(self.row_count(), 1)

    def test_equivalent_urls_share_a_code(self):
        self.assertEqual(link_to_short("https://A.com:443/x", self.db), link_to_short("https://a.com/x", self.db))
        self.assertEqual(self.row_count(), 1)

    def test_bad_url_stores_nothing(self):
        with self.assertRaises(ValueError):
            link_to_short("javascript:alert(1)", self.db)
        self.assertEqual(self.row_count(), 0)

    def test_forced_collisions_get_unique_codes_and_dedup_still_works(self):
        shortener.N = 1  # only 64 possible codes, so collisions are guaranteed
        urls = [f"https://a.com/{i}" for i in range(20)]
        codes = [link_to_short(u, self.db) for u in urls]
        self.assertEqual(len(set(codes)), len(urls))
        for url, code in zip(urls, codes):
            with self.subTest(url=url):
                self.assertEqual(self.stored_url(code), url)
                self.assertEqual(link_to_short(url, self.db), code)  # retrace finds its own code
        self.assertEqual(self.row_count(), len(urls))

    def test_full_table_raises_instead_of_looping_forever(self):
        shortener.N = 1
        signal.signal(signal.SIGALRM, lambda *_: self.fail("retry loop never ended"))
        signal.alarm(5)
        try:
            with self.assertRaises(RuntimeError):
                for i in range(200):
                    link_to_short(f"https://a.com/{i}", self.db)
        finally:
            signal.alarm(0)


class TestCheckCode(ShortenerTestCase):
    # These assume check_code returns (url, found). Update them if you change it to "url or None".
    def test_known_code_returns_its_url(self):
        code = link_to_short("https://a.com/x", self.db)
        url, found = check_code(code, self.db)
        self.assertTrue(found)
        self.assertEqual(url, "https://a.com/x")

    def test_unknown_code_is_not_found(self):
        url, found = check_code("zzzzzzz", self.db)
        self.assertFalse(found)

    def test_sql_in_code_is_treated_as_plain_text(self):
        link_to_short("https://a.com/x", self.db)
        url, found = check_code("x' OR '1'='1", self.db)
        self.assertFalse(found)
        check_code("x'; DROP TABLE links; --", self.db)
        self.assertEqual(self.row_count(), 1)  # table still exists and still has its row


class TestDatabase(ShortenerTestCase):
    def test_initdb_twice_keeps_existing_rows(self):
        link_to_short("https://a.com/x", self.db)
        initdb(self.db)
        self.assertEqual(self.row_count(), 1)

    def test_created_at_is_filled_in_automatically(self):
        code = link_to_short("https://a.com/x", self.db)
        created_at = self.db.execute("SELECT created_at FROM links WHERE code = ?", (code,)).fetchone()[0]
        self.assertRegex(created_at, r"^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d$")

    def test_duplicate_code_is_rejected_by_the_database(self):
        self.db.execute("INSERT INTO links(code, url) VALUES ('abc', 'https://a.com/1')")
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("INSERT INTO links(code, url) VALUES ('abc', 'https://a.com/2')")

    def test_duplicate_url_is_rejected_by_the_database(self):
        self.db.execute("INSERT INTO links(code, url) VALUES ('abc', 'https://a.com/1')")
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("INSERT INTO links(code, url) VALUES ('xyz', 'https://a.com/1')")

    def test_missing_url_is_rejected_by_the_database(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("INSERT INTO links(code, url) VALUES ('abc', NULL)")

    # STRICT converts values it can convert without loss (12345 -> '12345'), so use raw bytes
    def test_strict_table_rejects_wrong_types(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("INSERT INTO links(code, url) VALUES ('abc', X'00')")

    # :memory: can't show this, so use a real file: a link must survive closing the connection
    def test_link_survives_a_new_connection(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "test.db")
            first = sqlite3.connect(path)
            initdb(first)
            code = link_to_short("https://a.com/x", first)
            first.close()

            second = sqlite3.connect(path)
            try:
                url, found = check_code(code, second)
            finally:
                second.close()
        self.assertTrue(found)
        self.assertEqual(url, "https://a.com/x")


if __name__ == "__main__":
    unittest.main()
