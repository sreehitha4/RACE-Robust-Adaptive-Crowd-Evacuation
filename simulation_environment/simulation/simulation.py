from pathlib import Path

import numpy as np

from .agent import PedestrianAgent
from .collision import CollisionAvoidance
from .config import SimulationConfig
from .environment import Environment
from .ml_integration import MLTrajectoryAdapter
from .movement import MovementController
from .obstacle import ObstacleHandler
from .statistics import EvacuationStatistics
from .spatial_index import SpatialHash
from .trajectory import TrajectoryManager


class CrowdSimulation:
    """Headless, deterministic crowd simulation with optional RACE LSTM guidance."""

    def __init__(
        self,
        config=None,
        environment=None,
        predictor=None,
        project_root=None
    ):
        self.config = config or SimulationConfig()
        self.config.validate()

        self.project_root = Path(
            project_root or Path(__file__).resolve().parents[1]
        )

        self.environment = environment or Environment(
            self.config.room_width,
            self.config.room_height
        )

        checkpoint = self.project_root / self.config.checkpoint_path

        self.ml = MLTrajectoryAdapter(
            checkpoint if self.config.use_ml else None,
            predictor=predictor
        )

        self.trajectory = TrajectoryManager(
            self.config.sample_interval_seconds
        )

        self.collision = CollisionAvoidance(
            self.config.separation_distance,
            self.config.separation_weight,
            social_strength=self.config.sfm_strength,
            social_range=self.config.sfm_range,
            interaction_range=self.config.sfm_interaction_range
        )
        self.spatial_index = SpatialHash(self.config.spatial_cell_size)

        self.obstacles = ObstacleHandler(
            self.environment,
            self.config.obstacle_clearance
        )

        self.movement = MovementController(
            self.config,
            self.environment,
            self.collision,
            self.obstacles,
            self.spatial_index
        )

        self.rng = np.random.default_rng(
            self.config.random_seed
        )

        self.time = 0.0
        self.status = "ready"

        self.coordinate_system = (
            "ETH-UCY-compatible x/y coordinate units; "
            "not asserted to be metres"
        )

        # Tracks agents already counted as evacuated.
        self._counted_evacuations = set()

        self.agents = self._create_agents(
            self.config.agent_count
        )

        self.statistics = EvacuationStatistics(
            len(self.agents)
        )

        for agent in self.agents:
            self.trajectory.sample(
                agent,
                0.0,
                force=True
            )

    # --------------------------------------------------
    # AGENT INITIALIZATION
    # --------------------------------------------------

    def _create_agents(self, count):

        agents = []
        attempts = 0
        # Allocate the requested mall mix with largest-remainder rounding so
        # small simulations do not drift wildly from the configured scenario.
        profiles = self._sample_profiles(count)

        while len(agents) < count and attempts < count * 500:

            attempts += 1

            x = self.rng.uniform(
                2.0,
                self.environment.width - 2.0
            )

            y = self.rng.uniform(
                1.0,
                self.environment.height - 1.0
            )

            if not self.environment.is_walkable(
                x,
                y,
                self.config.agent_radius,
                self.config.obstacle_clearance
            ):
                continue

            if any(
                np.linalg.norm(
                    np.array([x, y]) - agent.position
                ) < 2.2 * self.config.agent_radius
                for agent in agents
            ):
                continue

            # Select the farther-side exit.
            exit_obj = min(
                self.environment.exits,
                key=lambda e: abs(e.x - x)
            )

            far_exit = max(
                self.environment.exits,
                key=lambda e: abs(e.x - x)
            )

            goal = (
                far_exit
                if abs(far_exit.x - x) > abs(exit_obj.x - x)
                else exit_obj
            )

            # Category quotas are fixed by the configured mall scenario;
            # individual speeds and within-category ordering remain seed-random.
            profile = profiles[len(agents)]
            agent = PedestrianAgent(
                len(agents) + 1,
                np.array([x, y]),
                goal.id,
                self.config.agent_radius,
                age_group=profile["age_group"],
                mobility_profile=profile["mobility_profile"],
                emotional_state=profile["emotional_state"],
                sensory_profile=profile["sensory_profile"],
                visual_category=profile["visual_category"],
                profile_color=profile["color"],
                # Profile speeds are already absolute horizontal speeds in m/s.
                # Do not multiply by the legacy global preferred_speed factor.
                desired_speed=profile["speed"],
                relaxation_time=profile["tau"],
                personal_space=profile["personal_space"]
            )

            agent.navigation_path = self.environment.find_path(
                agent.position,
                (goal.x, goal.y),
                agent.radius,
                self.config.obstacle_clearance
            )

            agents.append(agent)

        if len(agents) != count:
            raise RuntimeError(
                f"Could only place {len(agents)} of {count} agents; "
                "reduce count or obstacles."
            )

        return agents

    def _sample_profiles(self, count):
        """Create an exact, seeded demographic mix for the configured scenario."""
        weights = {
            "normal": self.config.mall_adult_share,
            "child": self.config.mall_child_share,
            "elderly": self.config.mall_elderly_share,
            "mobility_impaired": self.config.mall_mobility_share,
        }
        raw = {key: count * value for key, value in weights.items()}
        counts = {key: int(np.floor(value)) for key, value in raw.items()}
        remainder = count - sum(counts.values())
        ranked = sorted(
            weights,
            key=lambda key: (raw[key] - counts[key], weights[key]),
            reverse=True
        )
        for key in ranked[:remainder]:
            counts[key] += 1

        categories = [
            category
            for category, category_count in counts.items()
            for _ in range(category_count)
        ]
        self.rng.shuffle(categories)
        return [self._sample_profile(category) for category in categories]

    def _sample_truncated_normal(self, mean, sd, lower, upper):
        """Sample a normal speed distribution while excluding nonphysical tails."""
        for _ in range(100):
            value = float(self.rng.normal(mean, sd))
            if lower <= value <= upper:
                return value
        return float(np.clip(mean, lower, upper))

    def _sample_profile(self, category=None):
        """
        Sample a shopping-mall occupant.

        Composition shares are configurable scenario assumptions, not measured
        universal mall demographics. Speed parameters are horizontal movement
        values grounded in evacuation/pedestrian studies; actual speed emerges
        from desired speed plus LSTM/SFM interactions and obstacle constraints.
        """
        if category is None:
            category = self.rng.choice(
                ["normal", "child", "elderly", "mobility_impaired"],
                p=[
                    self.config.mall_adult_share,
                    self.config.mall_child_share,
                    self.config.mall_elderly_share,
                    self.config.mall_mobility_share,
                ],
            )

        if category == "normal":
            # BRE Table 51: non-disabled horizontal speed 1.30 +/- 0.21 m/s.
            age, mobility, emotion, sensory = "adult", "standard", "calm", "typical"
            speed = self._sample_truncated_normal(1.30, 0.21, 0.65, 1.85)
            tau, space, color = 0.50, 0.75, "#FFFFFF"
        elif category == "child":
            # Yao et al. (2023): horizontal evacuation speed 0.87 +/- 0.22 m/s.
            age, mobility, emotion, sensory = "child", "standard", "calm", "typical"
            speed = self._sample_truncated_normal(0.87, 0.22, 0.25, 1.55)
            tau, space, color = 0.55, 0.85, "#FFD166"
        elif category == "elderly":
            # BRE review: non-disabled adults >60 averaged 1.26 m/s.
            # SD=0.25 is a modelling spread (the cited review reports a range,
            # not an SD); lower tail allows slower older mall visitors.
            age, mobility, emotion, sensory = "elderly", "standard", "calm", "typical"
            speed = self._sample_truncated_normal(1.26, 0.25, 0.45, 1.85)
            tau, space, color = 0.70, 0.95, "#FF4D4D"
        elif category == "mobility_impaired":
            # BRE Table 51: mobility impairment 0.93 +/- 0.29 m/s.
            age, mobility, emotion, sensory = "adult", "mobility_aid", "calm", "typical"
            speed = self._sample_truncated_normal(0.93, 0.29, 0.20, 1.65)
            tau, space, color = 0.85, 1.05, "#3B82F6"
        else:
            raise ValueError(f"Unknown mall occupant category: {category}")

        return {
            "age_group": age,
            "mobility_profile": mobility,
            "emotional_state": emotion,
            "sensory_profile": sensory,
            "visual_category": category,
            "color": color,
            "speed": speed,
            "tau": tau,
            "personal_space": space,
        }

    # RESET
    # --------------------------------------------------

    def reset(self):

        config = self.config
        project_root = self.project_root
        predictor = self.ml.predictor

        self.__init__(
            config=config,
            environment=Environment(
                config.room_width,
                config.room_height
            ),
            predictor=predictor,
            project_root=project_root
        )

        return self.state()

    # --------------------------------------------------
    # LSTM PREDICTION
    # --------------------------------------------------

    def _update_predictions(self, sampled_agents):

        if not self.ml.enabled:
            return

        for agent in sampled_agents:

            observed = self.trajectory.model_input(agent)

            if observed is None:
                continue

            try:

                agent.predicted_trajectory = self.ml.predict(
                    observed
                )

                agent.last_prediction_at = self.time

            except Exception as exc:

                self.last_ml_error = (
                    f"Agent {agent.id}: {exc}"
                )

    # --------------------------------------------------
    # SIMULATION STEP
    # --------------------------------------------------

    def step(self, steps=1):

        if steps < 1:
            raise ValueError("steps must be >= 1")

        self.status = "running"

        for _ in range(steps):

            # Stop if simulation has reached its limit
            # or all pedestrians have evacuated.

            if (
                self.time >= self.config.max_simulation_seconds
                or all(
                    agent.state == "evacuated"
                    for agent in self.agents
                )
            ):
                self.status = "completed"
                break

            sampled = []

            # Record trajectories and update predictions.

            for agent in self.agents:

                if agent.state == "evacuated":
                    continue

                if self.trajectory.sample(
                    agent,
                    self.time
                ):
                    sampled.append(agent)

            self._update_predictions(sampled)

            # Only active pedestrians participate in movement.

            active = [
                agent
                for agent in self.agents
                if agent.state != "evacuated"
            ]

            # Build one spatial hash from the frame's active population.
            # Local queries replace repeated full-population force checks.
            self.spatial_index.rebuild(active)

            updates = [
                (agent, agent.predicted_trajectory)
                for agent in active
            ]

            for agent, prediction in updates:

                if agent.state == "evacuated":
                    continue

                nearby = self.spatial_index.query(
                    agent.position[0], agent.position[1],
                    self.config.sfm_interaction_range + self.config.spatial_cell_size
                )
                self.movement.update_agent(
                    agent, active, self.config.dt, prediction, neighbors=nearby
                )

            # Advance simulation time.

            self.time = round(
                self.time + self.config.dt,
                8
            )

            # ------------------------------------------
            # EVACUATION DETECTION
            # ------------------------------------------

            for agent in active:

                # Do not process an already evacuated agent.

                if agent.state == "evacuated":
                    continue

                # Do not count the same agent twice.

                if agent.id in self._counted_evacuations:
                    continue

                exit_obj = next(
                    (
                        exit_item
                        for exit_item in self.environment.exits
                        if exit_item.id == agent.goal_exit_id
                    ),
                    None
                )

                if exit_obj is None:
                    continue

                exit_position = np.array([
                    exit_obj.x,
                    exit_obj.y
                ])

                distance = np.linalg.norm(
                    agent.position - exit_position
                )

                if distance <= self.config.exit_radius:

                    agent.state = "evacuated"

                    agent.velocity[:] = 0.0

                    agent.evacuated_at = self.time

                    # Record this agent exactly once.

                    self._counted_evacuations.add(
                        agent.id
                    )

                    self.statistics.mark_evacuated(
                        self.time,
                        agent_id=agent.id
                    )

            # ------------------------------------------
            # COMPLETION CHECK
            # ------------------------------------------

            if all(
                agent.state == "evacuated"
                for agent in self.agents
            ):
                self.status = "completed"
                break

        return self.state()

    # --------------------------------------------------
    # RUN FULL SIMULATION
    # --------------------------------------------------

    def run(self, duration_seconds=None):

        duration = (
            duration_seconds
            if duration_seconds is not None
            else self.config.max_simulation_seconds
        )

        count = max(
            1,
            int(duration / self.config.dt)
        )

        for _ in range(count):

            if self.status == "completed":
                break

            self.step()

        return self.state()

    # --------------------------------------------------
    # EXPORT CURRENT STATE
    # --------------------------------------------------

    def state(self):

        from .export import StateExporter

        return StateExporter.to_dict(self)
