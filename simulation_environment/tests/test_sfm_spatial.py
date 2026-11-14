import unittest
import numpy as np

from simulation.agent import PedestrianAgent
from simulation.collision import CollisionAvoidance
from simulation.spatial_index import SpatialHash


class SFMSpatialTests(unittest.TestCase):
    def test_social_force_activates_before_contact(self):
        a = PedestrianAgent(1, [0.0, 0.0], "exit_east")
        b = PedestrianAgent(2, [0.0, 0.8], "exit_west")
        force, nearest, contact = CollisionAvoidance().social_force(a, [a, b])
        self.assertGreater(np.linalg.norm(force), 0.0)
        self.assertAlmostEqual(nearest, 0.8)
        self.assertFalse(contact)

    def test_spatial_hash_returns_local_agents(self):
        agents = [
            PedestrianAgent(1, [0.1, 0.1], "exit_east"),
            PedestrianAgent(2, [0.8, 0.1], "exit_east"),
            PedestrianAgent(3, [8.0, 8.0], "exit_east"),
        ]
        index = SpatialHash(cell_size=1.0)
        index.rebuild(agents)
        found = {a.id for a in index.query(0.0, 0.0, 1.5)}
        self.assertIn(1, found)
        self.assertIn(2, found)
        self.assertNotIn(3, found)

    def test_profile_generation_is_seed_reproducible(self):
        from simulation import CrowdSimulation, SimulationConfig
        cfg = SimulationConfig(agent_count=8, use_ml=False, random_seed=123)
        one = CrowdSimulation(cfg)
        two = CrowdSimulation(cfg)
        profiles_one = [(a.age_group, a.mobility_profile, a.emotional_state) for a in one.agents]
        profiles_two = [(a.age_group, a.mobility_profile, a.emotional_state) for a in two.agents]
        self.assertEqual(profiles_one, profiles_two)


if __name__ == "__main__":
    unittest.main()
