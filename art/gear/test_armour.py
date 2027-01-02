"""Every maker's armour with every other's: no piece may pass through its neighbour. The long list is in check_armour.py."""
import contextlib
import io
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import check_armour  # noqa: E402


class Mixed(unittest.TestCase):
    def test_no_mix_of_makers_passes_through_itself(self):
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            wrong = check_armour.clip()
        self.assertEqual(wrong, 0, said.getvalue())


if __name__ == "__main__":
    unittest.main()
