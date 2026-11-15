import unittest
from collections import Counter

import numpy as np

from simulation import CrowdSimulation, SimulationConfig
from simulation.export import StateExporter


class MallCalibrationTests(unittest.TestCase):
    def make_sim(self, seed=42, **kwargs):
        config = SimulationConfig(
            agent_count=1,
            random_seed=seed,
            use_ml=False,
            **kwargs,
        )
        return CrowdSimulation(config)

    def test_mall_profile_counts_follow_configured_shares(self):
        sim = self.make_sim()
        profiles = sim._sample_profiles(1000)
        counts = Counter(profile["visual_category"] for profile in profiles)
        self.assertEqual(counts["normal"], 700)
        self.assertEqual(counts["child"], 120)
        self.assertEqual(counts["elderly"], 100)
        self.assertEqual(counts["mobility_impaired"], 80)

    def test_profile_sampling_is_reproducible_for_same_seed(self):
        first = self.make_sim(seed=17)._sample_profiles(100)
        second = self.make_sim(seed=17)._sample_profiles(100)
        self.assertEqual(
            [(p["visual_category"], p["speed"]) for p in first],
            [(p["visual_category"], p["speed"]) for p in second],
        )

    def test_profile_speeds_are_horizontal_m_per_second(self):
        sim = self.make_sim()
        expected = {
            "normal": (1.30, 0.21),
            "child": (0.87, 0.22),
            "elderly": (1.26, 0.25),
            "mobility_impaired": (0.93, 0.29),
        }
        for category, (mean, sd) in expected.items():
            samples = np.array([
                sim._sample_profile(category)["speed"] for _ in range(3000)
            ])
            self.assertTrue(np.all(samples > 0))
            self.assertAlmostEqual(float(samples.mean()), mean, delta=0.035)
            self.assertAlmostEqual(float(samples.std()), sd, delta=0.045)

    def test_desired_speed_is_not_multiplied_by_legacy_global_factor(self):
        sim = self.make_sim(seed=8)
        for agent in sim.agents:
            self.assertGreater(agent.desired_speed, 0.2)
            self.assertLess(agent.desired_speed, 1.9)

    def test_population_shares_must_sum_to_one(self):
        with self.assertRaises(ValueError):
            SimulationConfig(
                mall_adult_share=0.7,
                mall_child_share=0.1,
                mall_elderly_share=0.1,
                mall_mobility_share=0.2,
            ).validate()

    def test_export_reports_actual_sampled_mall_mix(self):
        sim = self.make_sim()
        state = StateExporter.to_dict(sim)
        self.assertEqual(state["scenario_profile"], "shopping_mall")
        self.assertEqual(sum(state["profile_counts"].values()), 1)
        self.assertEqual(sum(state["profile_percentages"].values()), 100.0)


if __name__ == "__main__":
    unittest.main()
