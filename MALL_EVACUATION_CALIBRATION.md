# RACE Shopping-Mall Evacuation Calibration

## Scope

This calibration changes the default RACE population generator to a **shopping-mall scenario**. It calibrates the horizontal desired-speed distributions and introduces explicit, configurable scenario composition assumptions. It does not claim to be a statistically representative demographic census of all malls.

## Population composition

Default scenario shares:

| Model category | Share | Interpretation |
|---|---:|---|
| Normal adult | 70% | Adult visitors without a modelled mobility limitation |
| Child | 12% | Child visitors |
| Older adult | 10% | Older visitors, including people who remain independently mobile |
| Mobility-impaired | 8% | Visitors whose mobility limitation is represented in the movement model |

**Evidence status:** these four percentages are explicit RACE scenario assumptions, not measured mall-wide proportions. The reviewed BRE report states that occupant mix varies by building type and that it found insufficient data to quantify building-specific differences; it also notes that public-building occupant characteristics can vary by day and hour. It reports UK household disability prevalence and mobility impairment prevalence, but these are not mall visitor proportions. Do not cite the 8% RACE share as a measured mall disability rate.

For sensitivity analysis, vary `mall_mobility_share` across 0.04, 0.08, and 0.12, and adjust `mall_adult_share` so that all four shares still sum to 1.0. Also test child and older-adult shares against locally observed mall occupancy data when available.

The current visual categories are mutually exclusive for rendering. Real people can have overlapping attributes (e.g. older adult and mobility aid user); a future extension should separate visual display class from independent age, mobility, sensory, and assistance attributes.

## Horizontal desired-speed distributions

The simulator samples desired speeds in metres per second using truncated normal distributions. The lower and upper bounds prevent implausible tails; they are implementation bounds, not measured confidence intervals.

| Model category | Mean (m/s) | SD (m/s) | Evidence / qualification |
|---|---:|---:|---|
| Normal adult | 1.30 | 0.21 | BRE Global report, Table 51: non-disabled person, horizontal speed |
| Child | 0.87 | 0.22 | Yao et al. (2023): horizontal evacuation speed for children in a kindergarten drill |
| Older adult | 1.26 | 0.25* | BRE review reports mean 1.26 m/s for 189 non-disabled adults over 60; SD 0.25 is an explicit RACE modelling spread because that cited result reports a range, not an SD |
| Mobility-impaired | 0.93 | 0.29 | BRE Global report, Table 51: person with mobility impairment, horizontal speed |

`*` The older-adult standard deviation is a modelling assumption, not a directly reported statistic. Replace it when a better matched empirical sample is selected.

These are **horizontal movement** parameters. The kindergarten study reports a separate lower stair speed (0.55 ± 0.12 m/s for children aged 4–6); RACE's current room/corridor movement model does not model stairs separately, so that stair value is not used as a horizontal speed.

## How actual speed is produced

The sampled value is each agent's `desired_speed` in m/s. It is no longer multiplied by the legacy global `preferred_speed` factor, which previously inflated or distorted the group-specific values.

The desired speed is not a promise of actual speed. The existing movement controller still combines:
- destination/path direction;
- LSTM trajectory heading when available;
- SFM pedestrian interaction forces;
- obstacle-safe velocity checks;
- the configured maximum speed.

Congestion, local interactions, and obstacle avoidance therefore reduce or redirect actual movement where appropriate. This update does not add a new density-speed fundamental diagram; calibrating that relationship requires mall-specific trajectory or flow observations.

## Reproducibility and counts

The configured population shares are allocated using largest-remainder rounding, then category order and individual speeds are sampled using the configured random seed. This gives stable category counts for a given population size and exact reproducibility for a fixed seed.

The exported state now reports:
- `scenario_profile`;
- `profile_counts`;
- `profile_percentages`.

The default mall shares can be overridden in `SimulationConfig` or a JSON config:
```json
{
  "mall_adult_share": 0.70,
  "mall_child_share": 0.12,
  "mall_elderly_share": 0.10,
  "mall_mobility_share": 0.08
}
```
The four shares must sum to 1.0.

## Research limitations and validation plan

1. The composition shares are a baseline scenario, not a measured mall demographic distribution.
2. The cited movement studies use different countries, buildings, age definitions, instructions, and evacuation contexts. Their values are evidence-informed starting parameters, not a universal mall speed law.
3. BRE's review highlights the limited transferability of short-distance and controlled measurements to long-distance real evacuations.
4. The model currently treats older adults and mobility-impaired people as mutually exclusive display groups. Real overlap is not represented.
5. The current simulation is a single horizontal plane. Stair movement, escalators, lifts, pre-movement delay, family-group cohesion, shopping bags/strollers, and staff assistance are not newly modelled here.
6. Validate against video-derived trajectories or measured flow from the target mall, if permitted. Compare speed distributions, density-flow relationships, exit throughput, and evacuation-time distributions. Use multiple seeds and report confidence intervals.
7. Run sensitivity experiments with 4%, 8%, and 12% mobility-impaired shares; also vary child/older-adult shares and the desired-speed distributions.

## References

[1] J. Fraser-Mitchell, K. Boyce, S. Welch, G. Forbes-Pepitone, and C. Williams, *Fire Safety: Means of Escape for Disabled People*, BRE Global, prepared for the UK Department for Levelling Up, Housing and Communities, Final Report P117941-1007, Nov. 22, 2023 (published by HSE).

[2] Y. Yao, W. Lu, and L. Wang, “Experimental study on evacuation behaviour of children in a three-storey kindergarten,” *Heliyon*, vol. 9, no. 6, Art. no. e16533, 2023, doi: 10.1016/j.heliyon.2023.e16533.

[3] M. Davidich and G. Köster, “Predicting pedestrian flow: A methodology and a proof of concept based on real-life data,” *PLOS ONE*, vol. 8, no. 12, e83355, 2013, doi: 10.1371/journal.pone.0083355.
