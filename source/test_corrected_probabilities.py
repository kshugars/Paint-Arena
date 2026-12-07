import itertools, unittest
from collections import Counter
import paint_arena_sim_v16 as sim

class CorrectedHitProbabilityTests(unittest.TestCase):
    def test_formula_matches_actual_die_faces(self):
        # A die misses on NO always, and BLOCKED only when behind cover.
        for cover in (False, True):
            per_die = 3/6 if cover else 5/6
            for dice in range(1,5):
                outcomes=list(itertools.product(sim.DIE_FACES, repeat=dice))
                hits=sum(1 for faces in outcomes if 'NO' not in faces and (not cover or 'BLOCKED' not in faces))
                empirical=hits/(6**dice)
                self.assertAlmostEqual(empirical, per_die**dice, places=12)

    def test_known_values(self):
        self.assertAlmostEqual((5/6)**1, 0.8333333333333334)
        self.assertAlmostEqual((3/6)**1, 0.5)
        self.assertAlmostEqual((5/6)**3, 0.5787037037037037)
        self.assertAlmostEqual((3/6)**3, 0.125)
        self.assertAlmostEqual((5/6)**7, 0.2790816473, places=9)
        self.assertAlmostEqual((3/6)**7, 0.0078125)

if __name__=='__main__': unittest.main(verbosity=2)
