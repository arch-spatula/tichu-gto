import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from src.hand_structure import FIELDS
from src.range_features import rebuild
from src.range_html import render
from src.range_store import collect
from src.range_summary import summarize


class RangeHtmlTests(unittest.TestCase):
    def test_report_matches_real_pairs_and_excludes_private_cards(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "dataset.sqlite"
            run = "preview</script>"
            collect(path, run, 50000, per_bucket=1)
            rebuild(path, run)
            html = render(path, run)
            self.assertNotIn(run, html)
            payload = html.split('<script id="report" type="application/json">')[1].split("</script>")[0]
            self.assertNotIn('"deck"', payload)
            self.assertNotIn('"hand"', payload)
            report = json.loads(payload)
            details = report.pop("details")
            self.assertEqual(set(report.pop("fields")), set(FIELDS))
            self.assertEqual(report, json.loads(json.dumps(summarize(path, run))))
            self.assertEqual(set(details), {"kings", "queens", "mahjong", "dog", "minimum_plays", *FIELDS})
            for values in details.values():
                for i, cell in enumerate(report["cells"]):
                    self.assertEqual(sum(rows[i]["n"] for rows in values.values()), cell["n"])
            expected = summarize(path, run, bombs=0)["cells"]
            self.assertEqual(details["bombs"]["0"], json.loads(json.dumps(expected)))
            expected = summarize(path, run, dog=0)["cells"]
            self.assertEqual(details["dog"]["0"], json.loads(json.dumps(expected)))
