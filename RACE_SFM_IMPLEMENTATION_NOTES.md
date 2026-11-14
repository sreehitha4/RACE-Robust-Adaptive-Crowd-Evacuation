# RACE SFM + heterogeneous-agent update

## Included
- Seeded heterogeneous pedestrian profile sampling in `simulation_environment/simulation/simulation.py`.
- Agent demographic/mobility/emotion metadata, display colour, personal-space preference, and SFM telemetry in `agent.py`.
- Pedestrian Social Force Model repulsion in `collision.py`.
- LSTM/goal heading plus SFM reactive velocity update in `movement.py`.
- Uniform spatial hash in the new `spatial_index.py`, used by the simulation step for local-neighbour queries.
- SFM/profile telemetry in the simulation state exporter.
- Frontend profile colours, purple SFM ring/force vector, red physical-contact ring, and expanded inspector fields.
- Three new backend tests in `simulation_environment/tests/test_sfm_spatial.py`.

## Important research caveats
- The profile probabilities and speed/relaxation ranges are prototype assumptions, not measured demographic distributions. They must be calibrated and cited before use as empirical claims.
- The current SFM implementation adds pedestrian-pedestrian repulsion. Obstacle avoidance still uses the pre-existing obstacle handler's safe-velocity constraint; it is not yet an explicit obstacle-force term.
- LSTM predictions are used as a heading preference. SFM modifies the local velocity response; it does not replace the trajectory predictor.
- Purple indicates an active pedestrian-avoidance force above the configured threshold. Red indicates detected physical body contact/overlap.
- Profile sampling is reproducible for a fixed random seed. Different seeds can produce different population mixes.

## Validation
- `python -m pytest -q` in `simulation_environment`: 13 passed.
- `python -m compileall -q simulation`: passed.
- Frontend tests/build could not be validated in this environment because the ZIP does not include installed npm dependencies (`@types/node` and Vite types were unavailable). Run `npm ci`, then `npm test` and `npm run build` locally.
- The uploaded ZIP does not contain the FastAPI `server/` directory. The frontend and simulation files are updated, but any server-side WebSocket/API field mapping in your separate local server must be checked against the new agent fields.
