import os
import tempfile
import unittest
from pathlib import Path

from check_configs import check_file

GOOD = """\
contact_form:
    steps:
        - visit: "https://example.gov/contact"
        - fill_in:
              - name: first
                selector: "#first"
                value: $NAME_FIRST
        - click_on:
              - selector: "#submit"
    success:
        body:
            contains: "Thank you"
"""


class CheckFileTest(unittest.TestCase):
    def check(self, text, name="states/XX/governor.yaml", raw=None):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / name
            path.parent.mkdir(parents=True)
            path.write_bytes(raw if raw is not None else text.encode())
            # check_file looks at the path relative to the repo root.
            cwd = os.getcwd()
            os.chdir(tmp)
            try:
                return check_file(Path(name))
            finally:
                os.chdir(cwd)

    def test_good_config_passes(self):
        self.assertEqual(self.check(GOOD), [])

    def test_unknown_variable(self):
        problems = self.check(GOOD.replace("$NAME_FIRST", "$NAME_FRIST"))
        self.assertTrue(any("unknown variable $NAME_FRIST" in p for p in problems))

    def test_missing_required_key(self):
        problems = self.check(GOOD.replace('                selector: "#first"\n', ""))
        self.assertTrue(any("missing selector" in p for p in problems))

    def test_unknown_step_type(self):
        problems = self.check(GOOD.replace("click_on:", "click:"))
        self.assertTrue(any("unknown step type 'click'" in p for p in problems))

    def test_duplicate_key(self):
        problems = self.check(GOOD.replace("contains:", 'contains: "a"\n            contains:'))
        self.assertTrue(any("duplicate key" in p for p in problems))

    def test_missing_success(self):
        problems = self.check(GOOD.split("    success:")[0])
        self.assertTrue(any("success is missing" in p for p in problems))

    def test_text_hygiene(self):
        problems = self.check(None, raw=GOOD.replace("\n", "\r\n").rstrip().encode())
        self.assertTrue(any("CRLF" in p for p in problems))
        self.assertTrue(any("newline at the end" in p for p in problems))

    def test_congress_file_name_and_bioguide(self):
        self.assertEqual(self.check("bioguide: A000001\n" + GOOD, name="congress/A000001.yaml"), [])
        problems = self.check("bioguide: A000002\n" + GOOD, name="congress/A000001.yaml")
        self.assertTrue(any("doesn't match" in p for p in problems))
        problems = self.check(GOOD, name="congress/cotton.yaml")
        self.assertTrue(any("bioguide ID" in p for p in problems))


if __name__ == "__main__":
    unittest.main()
