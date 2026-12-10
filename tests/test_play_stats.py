# ------------------------------------------------------------
# tests/test_play_stats.py
# Automatic checks for play_stats.py: hours played and last played date,
# read from Steam's files (fake files in a temporary folder).
# (run: python -m unittest discover -s tests)
# ------------------------------------------------------------

import datetime
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import play_stats

LOGIN_USERS = '''"users"
{
\t"76561197960265729"
\t{
\t\t"AccountName"\t\t"other"
\t\t"MostRecent"\t\t"0"
\t}
\t"76561197960265738"
\t{
\t\t"AccountName"\t\t"gcr"
\t\t"MostRecent"\t\t"1"
\t}
}
'''

LOCAL_CONFIG = '''"UserLocalConfigStore"
{
\t"Software"
\t{
\t\t"Valve"
\t\t{
\t\t\t"Steam"
\t\t\t{
\t\t\t\t"apps"
\t\t\t\t{
\t\t\t\t\t"1245620"
\t\t\t\t\t{
\t\t\t\t\t\t"LastPlayed"\t\t"1765000000"
\t\t\t\t\t\t"Playtime"\t\t"7440"
\t\t\t\t\t}
\t\t\t\t\t"620"
\t\t\t\t\t{
\t\t\t\t\t\t"Playtime"\t\t"45"
\t\t\t\t\t}
\t\t\t\t}
\t\t\t}
\t\t}
\t}
}
'''


class ParseTests(unittest.TestCase):
    def test_parse_vdf_reads_nested_blocks(self):
        data = play_stats.parse_vdf('"a"\n{\n\t"b"\t"1"\n\t"c"\n\t{\n\t\t"d"\t"x \\"y\\""\n\t}\n}\n')
        self.assertEqual(data, {"a": {"b": "1", "c": {"d": 'x "y"'}}})


class LoadTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.steam = self.temp.name
        os.makedirs(os.path.join(self.steam, "config"))
        with open(os.path.join(self.steam, "config", "loginusers.vdf"), "w", encoding="utf-8") as f:
            f.write(LOGIN_USERS)

    def write_local_config(self, account_id, text):
        folder = os.path.join(self.steam, "userdata", str(account_id), "config")
        os.makedirs(folder)
        with open(os.path.join(folder, "localconfig.vdf"), "w", encoding="utf-8") as f:
            f.write(text)

    def test_reads_the_most_recent_user(self):
        # SteamID 76561197960265738 is the userdata folder 10 (the short "account id").
        self.write_local_config(10, LOCAL_CONFIG)
        self.write_local_config(1, LOCAL_CONFIG.replace("7440", "1"))   # the other user
        stats = play_stats.load_play_stats(self.steam)
        self.assertEqual(stats["1245620"], {"minutes": 7440, "last_played": 1765000000})
        self.assertEqual(stats["620"], {"minutes": 45, "last_played": 0})

    def test_missing_files_give_no_stats(self):
        self.assertEqual(play_stats.load_play_stats(self.steam), {})
        self.assertEqual(play_stats.load_play_stats(None), {})

    def test_broken_file_gives_no_stats(self):
        self.write_local_config(10, '"UserLocalConfigStore" { "Software" ')
        self.assertEqual(play_stats.load_play_stats(self.steam), {})


class FormatTests(unittest.TestCase):
    def test_playtime(self):
        self.assertEqual(play_stats.format_playtime(0), "Never played")
        self.assertEqual(play_stats.format_playtime(45), "45 min played")
        self.assertEqual(play_stats.format_playtime(150), "2.5 h played")
        self.assertEqual(play_stats.format_playtime(7440), "124 h played")

    def test_last_played(self):
        now = datetime.datetime(2026, 12, 10, 20, 0)
        def ago(**kwargs):
            return int((now - datetime.timedelta(**kwargs)).timestamp())
        self.assertEqual(play_stats.format_last_played(0, now), "")
        self.assertEqual(play_stats.format_last_played(ago(hours=2), now), "Last played today")
        self.assertEqual(play_stats.format_last_played(ago(days=1), now), "Last played yesterday")
        self.assertEqual(play_stats.format_last_played(ago(days=3), now), "Last played 3 days ago")
        old = int(datetime.datetime(2025, 3, 12, 18, 0).timestamp())
        self.assertEqual(play_stats.format_last_played(old, now), "Last played 12 Mar 2025")


if __name__ == "__main__":
    unittest.main()
