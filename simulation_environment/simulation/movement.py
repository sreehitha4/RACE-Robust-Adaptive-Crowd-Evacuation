import numpy as np


class MovementController:
    def __init__(self, config, environment, collision, obstacle_handler, spatial_index=None):
        self.config, self.environment = config, environment
        self.collision, self.obstacles = collision, obstacle_handler
        self.spatial_index = spatial_index

    @staticmethod
    def _unit(vector):
        n = float(np.linalg.norm(vector))
        return vector/n if n > 1e-9 else np.zeros(2)

    def desired_velocity(self, agent, agents, prediction=None):
        exit_obj = next(e for e in self.environment.exits if e.id == agent.goal_exit_id)
        if agent.navigation_path:
            while agent.waypoint_index < len(agent.navigation_path)-1 and np.linalg.norm(np.asarray(agent.navigation_path[agent.waypoint_index])-agent.position) < 0.45:
                agent.waypoint_index += 1
            target = np.asarray(agent.navigation_path[min(agent.waypoint_index, len(agent.navigation_path)-1)])
        else:
            target = np.array([exit_obj.x, exit_obj.y])
        goal = self._unit(target-agent.position)
        direction = self.config.goal_weight * goal
        # LSTM supplies a macro-navigation heading cue; SFM remains the reactive layer.
        if prediction is not None and len(prediction):
            pred_direction = self._unit(np.asarray(prediction[0])-agent.position)
            if np.linalg.norm(pred_direction) > 0:
                direction += self.config.prediction_weight * pred_direction
        return self._unit(direction) * agent.desired_speed

    def update_agent(self, agent, agents, dt, prediction=None, neighbors=None):
        desired = self.desired_velocity(agent, agents, prediction)
        local_agents = neighbors if neighbors is not None else agents
        social_force, nearest, contact = self.collision.social_force(agent, local_agents)
        agent.sfm_force = social_force
        agent.sfm_force_magnitude = float(np.linalg.norm(social_force))
        agent.sfm_active = agent.sfm_force_magnitude >= self.config.sfm_visual_threshold
        agent.nearest_neighbor_distance = nearest
        agent.collision_contact = contact

        # Social-force relaxation toward LSTM/global desired velocity plus local repulsion.
        tau = max(agent.relaxation_time, 1e-3)
        acceleration = (desired-agent.velocity)/tau + social_force
        velocity = agent.velocity + acceleration*dt
        speed = float(np.linalg.norm(velocity))
        max_speed = min(self.config.max_speed, max(agent.desired_speed*1.35, 0.1))
        if speed > max_speed:
            velocity = velocity/speed*max_speed
        velocity = self.obstacles.safe_velocity(agent.position, velocity, dt, agent.radius)

        # Hard contact prevention remains a final safety guard, not the SFM trigger.
        candidate_velocity = velocity
        for angle in (0.0, 0.45, -0.45, 0.9, -0.9, 1.35, -1.35, 1.8, -1.8):
            c, s = np.cos(angle), np.sin(angle)
            trial = np.array([c*velocity[0]-s*velocity[1], s*velocity[0]+c*velocity[1]])
            candidate = agent.position + trial*dt
            if not self.obstacles.is_position_safe(candidate, agent.radius):
                continue
            collision = False
            for other in local_agents:
                if other.id == agent.id or other.state == "evacuated":
                    continue
                if np.linalg.norm(candidate-other.position) < agent.radius+other.radius-1e-6:
                    collision = True
                    break
            if not collision:
                candidate_velocity = trial
                break
        else:
            candidate_velocity = np.zeros(2)
        candidate = agent.position + candidate_velocity*dt
        if self.obstacles.is_position_safe(candidate, agent.radius):
            agent.position = candidate
            agent.velocity = candidate_velocity
        else:
            agent.velocity = np.zeros(2)
