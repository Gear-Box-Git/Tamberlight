"""Every maker's armour with every other's: no piece may pass through its neighbour. The long lists are in
check_armour.py (standing, as the models were made) and check_posed.py (every pose and body)."""
import contextlib
import io
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import check_armour  # noqa: E402
import check_posed  # noqa: E402


class Mixed(unittest.TestCase):
    def test_no_mix_of_makers_passes_through_itself(self):
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            wrong = check_armour.clip()
        self.assertEqual(wrong, 0, said.getvalue())

    def test_no_mix_grows_a_new_fault_when_people_move(self):
        bad = check_posed.check(check_posed.read(check_posed.SHORT))
        self.assertEqual(check_posed.news(bad, "short"), {})


if __name__ == "__main__":
    unittest.main()
