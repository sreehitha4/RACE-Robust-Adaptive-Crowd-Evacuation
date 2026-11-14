from collections import deque
from dataclasses import dataclass, field
import numpy as np


@dataclass
class PedestrianAgent:
    id: int
    position: np.ndarray
    goal_exit_id: str
    radius: float = 0.22
    velocity: np.ndarray = field(default_factory=lambda: np.zeros(2, dtype=np.float64))
    state: str = "walking"
    trajectory_history: deque = field(default_factory=lambda: deque(maxlen=8))
    predicted_trajectory: np.ndarray | None = None
    evacuated_at: float | None = None
    last_prediction_at: float = -1e9
    navigation_path: list = field(default_factory=list)
    waypoint_index: int = 0
    age_group: str = "adult"
    mobility_profile: str = "standard"
    emotional_state: str = "calm"
    sensory_profile: str = "typical"
    visual_category: str = "normal"
    profile_color: str = "#FFFFFF"
    desired_speed: float = 1.15
    relaxation_time: float = 0.5
    personal_space: float = 0.75
    sfm_active: bool = False
    sfm_force: np.ndarray = field(default_factory=lambda: np.zeros(2, dtype=np.float64))
    sfm_force_magnitude: float = 0.0
    nearest_neighbor_distance: float | None = None
    collision_contact: bool = False

    def __post_init__(self):
        self.position = np.asarray(self.position, dtype=np.float64)
        self.velocity = np.asarray(self.velocity, dtype=np.float64)
        self.sfm_force = np.asarray(self.sfm_force, dtype=np.float64)

    def record_position(self):
        self.trajectory_history.append(self.position.astype(np.float32).copy())

    def to_dict(self):
        return {
            "id": self.id, "x": float(self.position[0]), "y": float(self.position[1]),
            "vx": float(self.velocity[0]), "vy": float(self.velocity[1]),
            "radius": float(self.radius), "state": self.state, "goal_exit_id": self.goal_exit_id,
            "trajectory_history": [p.tolist() for p in self.trajectory_history],
            "predicted_trajectory": self.predicted_trajectory.tolist() if self.predicted_trajectory is not None else [],
            "age_group": self.age_group,
            "mobility_profile": self.mobility_profile,
            "emotional_state": self.emotional_state,
            "sensory_profile": self.sensory_profile,
            "visual_category": self.visual_category,
            "profile_color": self.profile_color,
            "desired_speed": float(self.desired_speed), "personal_space": float(self.personal_space),
            "sfm_active": bool(self.sfm_active),
            "sfm_force": self.sfm_force.tolist(), "sfm_force_magnitude": float(self.sfm_force_magnitude),
            "nearest_neighbor_distance": (float(self.nearest_neighbor_distance) if self.nearest_neighbor_distance is not None else None),
            "collision_contact": bool(self.collision_contact),
        }
