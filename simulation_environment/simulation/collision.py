import numpy as np


class CollisionAvoidance:
    """Social-force pedestrian repulsion plus backwards-compatible separation API."""
    def __init__(self, separation_distance=0.75, weight=1.15,
                 social_strength=2.0, social_range=0.35, interaction_range=2.0):
        self.separation_distance = float(separation_distance)
        self.weight = float(weight)
        self.social_strength = float(social_strength)
        self.social_range = max(float(social_range), 1e-6)
        self.interaction_range = float(interaction_range)

    @staticmethod
    def _direction(delta, agent_id, other_id):
        distance = float(np.linalg.norm(delta))
        if distance > 1e-9:
            return delta / distance, distance
        angle = ((int(agent_id) * 37 + int(other_id) * 17) % 360) * np.pi / 180
        return np.array([np.cos(angle), np.sin(angle)]), 0.0

    def separation_vector(self, agent, agents):
        force = np.zeros(2, dtype=np.float64)
        for other in agents:
            if other.id == agent.id or other.state == "evacuated":
                continue
            direction, distance = self._direction(agent.position-other.position, agent.id, other.id)
            desired = max(self.separation_distance, agent.radius + other.radius)
            if distance < desired:
                force += direction * ((desired-distance)/desired)
        return force * self.weight

    def social_force(self, agent, agents):
        """Helbing-style exponential repulsion; returns force, nearest distance, contact."""
        force = np.zeros(2, dtype=np.float64)
        nearest = None
        contact = False
        for other in agents:
            if other.id == agent.id or other.state == "evacuated":
                continue
            direction, distance = self._direction(agent.position-other.position, agent.id, other.id)
            nearest = distance if nearest is None else min(nearest, distance)
            combined = agent.radius + other.radius
            # Personal-space preference expands the soft interaction boundary;
            # physical contact is still determined only by body radii.
            preferred = max(combined, 0.5 * (agent.personal_space + other.personal_space))
            contact = contact or distance <= combined
            if distance <= self.interaction_range:
                magnitude = self.social_strength * np.exp(np.clip((preferred-distance)/self.social_range, -30, 6))
                force += direction * magnitude
        return force, nearest, contact
