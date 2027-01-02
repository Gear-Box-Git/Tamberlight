"""python -m unittest art.places.test_writing     Words fit the thing they are written on, and the check that says so works."""
import unittest

from . import writing
from .faults import Shapes
from .kit.mesh import SERIF, Mesh, ry, rz
from .kit.place import Place
from .kits import concourse, props

WORDS = (("AUREL CORRIN", 0.082), ("Steward. He finished the Ring.", 0.037), ("Year 33", 0.037))


def found(fill):
    m, p = Mesh(), Place("test")
    m.box("concrete", (3, 3, 0.1), (0, 0, -0.05), bevel=0)
    fill(m)
    p.own_mesh("m", m)
    return {k for k, v in writing.look(p, Shapes().add(m).done()).items() if v}


class Writing(unittest.TestCase):
    def test_a_plaque_is_as_wide_as_its_words(self):
        self.assertEqual(found(lambda m: concourse.plaque(m, WORDS, (0, 0, 0))), set())

    def test_a_name_wider_than_its_plate_is_found(self):
        def old(m):
            m.box("bronze", (0.9, 0.5, 0.01), (0, 0, 0.005), bevel=0.003)
            m.text("bronze", "AUREL CORRIN", 0.1, (0, 0, 0.01), depth=0.003, font=SERIF)
        self.assertEqual(found(old), {"over"})

    def test_the_other_faults_are_found(self):
        on = (0, 0, 0.001)
        self.assertEqual(found(lambda m: m.text("black", "UP", 0.1, on, rz(180))), {"turned"})
        self.assertEqual(found(lambda m: m.text("black", "AIR", 0.1, (0, 0, 0.6))), {"nothing"})
        self.assertEqual(found(lambda m: m.text("black", "AIR", 0.1, on).text("black", "WATER", 0.1, (0.05, 0.02, 0.001))), {"crossing"})
        self.assertEqual(found(lambda m: m.text("black", "AIR", 0.003, on)), {"tiny"})
        self.assertEqual(found(lambda m: m.text("black", "AIR", 0.1, on).box("red", (1, 1, 0.01), (0, 0, 0.03))), {"hidden"})

    def test_labels_of_totes_fit_their_cards(self):
        for words in ("FIRST AID", "FILTERS", "HOSE ENDS", "TO ORU", "A"):
            self.assertEqual(found(lambda m: props.tote(m, (0, 0, 0.3), 0, (0.5, 0.36, 0.4), "#2F5A5C", words)), set(), words)


if __name__ == "__main__":
    unittest.main()
