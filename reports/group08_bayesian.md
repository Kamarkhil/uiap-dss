# Group 8: Bayesian Reasoning for Uncertain Room Availability

Implements Assignment 8 (Agent B) with the shared interface in `CONTRACTS.md`:
`run(input_data: dict) -> dict`, task `estimate_availability`, required payload
fields `room_id` and `evidence`.

## Files

| Location | Purpose |
| --- | --- |
| `modules/group08_bayesian.py` | Bayesian network, exact enumeration, likelihood weighting and the public `run()` |
| `tests/test_group08.py` | Required tests T1-T5 plus model, inference and contract tests |
| `data/group08_bayes_model.json` | Network structure and CPTs, written by `python -m modules.group08_bayesian --export` |
| `data/group08_request.json` | Demonstration request |
| `reports/group08_demo.py` | Demonstration: `python -m reports.group08_demo` |
| `reports/group08_bayesian.md` | This report |

No file outside these was changed, and no extra package is needed: the module uses
only the Python standard library and the shared `shared/` helpers.

## The Bayesian network

All variables are Boolean. The query variable is `Available`: the room can really
be used for a new class in the slot.

```
EquipmentFault --> Maintenance --> MaintenanceReported
                        |
                        v
ScheduledUse -----> Available <----- UnexpectedEvent
                        |
                        v
                  SensorOccupied
```

| Variable | Meaning | Parents |
| --- | --- | --- |
| `ScheduledUse` | The timetable already has a class in the room | none |
| `EquipmentFault` | Projector, computers or other equipment is faulty | none |
| `UnexpectedEvent` | An unreported exam, meeting or visit uses the room | none |
| `Maintenance` | Maintenance work is actually taking place | EquipmentFault |
| `MaintenanceReported` | A maintenance notice reached the system (noisy) | Maintenance |
| `Available` | The room can be used for a new class | ScheduledUse, Maintenance, UnexpectedEvent |
| `SensorOccupied` | The occupancy sensor says the room is in use (noisy) | Available |

### Conditional probability tables

Every number below is a **synthetic assumption** chosen by Group 8 for the simulated
university; none is estimated from real data (`parameter_source:
synthetic_assumptions`). Each row sums to 1 and the module rejects any table that
does not.

| Entry | P(true) |
| --- | --- |
| P(ScheduledUse) | 0.35 |
| P(EquipmentFault), classroom profile | 0.05 |
| P(EquipmentFault), laboratory profile | 0.12 |
| P(UnexpectedEvent) | 0.08 |
| P(Maintenance \| EquipmentFault = T) | 0.60 |
| P(Maintenance \| EquipmentFault = F) | 0.03 |
| P(MaintenanceReported \| Maintenance = T) | 0.85 |
| P(MaintenanceReported \| Maintenance = F) | 0.02 |
| P(SensorOccupied \| Available = T) | 0.07 |
| P(SensorOccupied \| Available = F) | 0.80 |

| ScheduledUse | Maintenance | UnexpectedEvent | P(Available) |
| --- | --- | --- | --- |
| F | F | F | 0.97 |
| F | F | T | 0.25 |
| F | T | F | 0.05 |
| F | T | T | 0.00 |
| T | F | F | 0.08 |
| T | F | T | 0.02 |
| T | T | F | 0.01 |
| T | T | T | 0.00 |

A room with computers (or an ID starting with `LAB`) uses the laboratory profile,
which only changes the prior of `EquipmentFault`.

The room's `status` in the shared `data/rooms.json` is also used as evidence:
`available` adds nothing, `occupied` sets `ScheduledUse = true` and `unavailable`
sets `Available = false`. A value given in the request wins over the room status,
with a warning. `use_room_status: false` switches this off.

## Inference

1. **Exact inference by enumeration** (AIMA ENUMERATION-ASK), written from first
   principles: P(A | e) = α Σ over the hidden variables of the joint, where the
   joint is the product of the CPT entries (chain rule) and α = 1 / P(e).
2. **Likelihood weighting** (optional extension): evidence variables are fixed,
   the others are sampled in topological order, and each sample is weighted by the
   probability of the evidence. With a fixed `seed` the result is reproducible.
3. **Checks**: a brute-force sum over all 128 worlds, a hand calculation, an
   independent NumPy joint table and, where installed, pgmpy's variable
   elimination give the same answers as enumeration.

Bayes' rule behind the update: P(A | E) = P(E | A) P(A) / P(E). A probability is a
degree of belief given the model and the evidence. It is not a guarantee: a room
with P(Available) = 0.97 can still turn out to be busy.

## Worked example

For a classroom, by hand:

- P(Maintenance) = 0.05 × 0.60 + 0.95 × 0.03 = 0.0585
- P(MaintenanceReported) = 0.0585 × 0.85 + 0.9415 × 0.02 = 0.068555
- P(Maintenance | report) = 0.049725 / 0.068555 = 0.7253

So a maintenance report makes real maintenance very likely, and the probability
that room R101 is available falls sharply:

| Evidence for R101 | P(Available) | Change from prior |
| --- | --- | --- |
| none (prior) | 0.5851 | 0 |
| maintenance_reported = true | 0.1941 | -0.3909 |
| maintenance_reported = false | 0.6139 | +0.0288 |
| sensor_occupied = true | 0.1098 | -0.4752 |
| scheduled_use = false, sensor_occupied = false | 0.9666 | +0.3816 |

A laboratory (LAB1) has a lower prior, 0.5617, because faults are more likely.
Room R303 has status `unavailable` in the shared dataset, so its probability is 0.

Exact against approximate, for R101 with a maintenance report: enumeration gives
0.194148; likelihood weighting with 20,000 samples (seed 42) gives 0.196663, an
absolute error of 0.0025.

## Input contract

| Payload field | Required | Format |
| --- | --- | --- |
| `room_id` | yes | A room ID from `data/rooms.json`, e.g. `R101` |
| `evidence` | yes | Object of Boolean observations; `{}` means no evidence; `null` values mean "not observed" |
| `method` | no | `exact` (default), `likelihood_weighting` or `both` |
| `num_samples`, `seed` | no | Positive integer (default 20,000) and integer (default 42) for sampling |
| `include_cpts` | no | `true` adds every CPT to `model_details` |
| `use_room_status` | no | `false` ignores the room's status in the dataset |

Evidence names may be written `maintenance_reported` or `MaintenanceReported`:
`scheduled_use`, `equipment_fault`, `unexpected_event`, `maintenance`,
`maintenance_reported`, `available`, `sensor_occupied`.

Example (`data/group08_request.json`):

```json
{"request_id": "G8-DEMO-001", "task": "estimate_availability",
 "context": {"dataset_version": "1.0", "simulation": true},
 "payload": {"room_id": "R101", "evidence": {"maintenance_reported": true}}}
```

## Output contract

| Result field | Meaning |
| --- | --- |
| `room_id`, `evidence`, `model_version` | As in the assignment's expected output |
| `probability_available` | P(Available = true \| evidence) |
| `availability_probability` | The same value, under the field name Group 10 reads |
| `probability_unavailable` | 1 - probability_available |
| `prior_probability_available`, `change_from_prior` | Comparison with no evidence |
| `evidence_probability` | P(evidence) |
| `evidence_from_room_record`, `room_status`, `room_profile` | What the dataset contributed |
| `estimate_type` | `static_evidence_conditioned` (the label asked for in section K) |
| `probability_source` | `group08_bayesian`, the source name Group 10 uses |
| `integration_note` | Warning not to multiply this estimate with Group 9's |
| `model_details` | Variables, edges, query variable and parameter source |
| `approximate_inference` | Only with `method` `likelihood_weighting` or `both` |
| `warnings` | For example, a request value that overrides the room status |

| Status | When |
| --- | --- |
| `success` | A posterior was computed |
| `no_solution` | The evidence is impossible under the model, P(evidence) = 0 (for example maintenance, an unexpected event and `available = true` together) |
| `invalid_input` | Wrapper errors from `validate_request`, wrong task, missing field, unknown room (`UNKNOWN_ROOM`), unknown or non-Boolean evidence (`INVALID_EVIDENCE`), the same variable given as true and false (`CONTRADICTORY_EVIDENCE`) |
| `error` | The shared dataset cannot be loaded, or an unexpected failure |

`metrics` holds `runtime_ms`, `cpt_lookups` and `network_variables`.

## Integration

| Group | How it uses Group 8 |
| --- | --- |
| G1 | Dispatches task `estimate_availability` to `modules.group08_bayesian.run` |
| Shared dataset / G6 | Group 8 reads the room record through `shared/loader.py`; its status becomes evidence |
| G9 | Group 9 forecasts availability over time. The two estimates describe the same room and are not independent, so they must never be multiplied. Group 8's result is labelled `static_evidence_conditioned` |
| G10 | Put `availability_probability` from Group 8's result into the option, with `unavailable_utility`; Group 10 then reports `probability_source: group08_bayesian`. When an option also has Group 9's forecast, Group 10 requires the caller to choose one source |

Test T5 runs this exact path through Group 10's real `run()`: for R101 with a
maintenance report and suitability 0.9, the expected utility is 0.1941 × 0.9 = 0.1747.

## Tests

Run `python -m pytest -v tests/test_group08.py` (all tests: `python -m pytest -v`).

| Test | Input | Expected result | Check |
| --- | --- | --- | --- |
| T1 | No evidence | Valid prior probability | `success`, 0.5851 for R101, equal to the prior |
| T2 | Maintenance evidence | Updated posterior | Falls to 0.1941; equals Bayes' rule computed term by term |
| T3 | Contradictory or impossible evidence | Clear error or zero-probability handling | `invalid_input` with `CONTRADICTORY_EVIDENCE`; impossible evidence gives `no_solution` |
| T4 | Complete probability distribution | Sums to 1 | The joint over 128 worlds and every posterior sum to 1 |
| T5 | Group 10 requests probability | Compatible result | Group 10's `run()` accepts the value and computes the expected utility |

The other tests check a hand calculation, enumeration against brute force for all
27 combinations of three observations, likelihood weighting (error below 0.02 and
reproducible), the room status and laboratory profile from the shared dataset,
rejected requests and models (bad CPT sums, missing rows, unknown parents, cycles),
that `data/group08_bayes_model.json` matches the code, the sensitivity analysis,
and agreement with NumPy and pgmpy. Result: 15 passed, 1 skipped (pgmpy is not in
`requirements.txt`; `pip install pgmpy` runs that test too).

## Sensitivity

Each CPT entry was moved by ±0.05 (`sensitivity_analysis`). For R101 with a
maintenance report, the answer depends most on the false-report rate
P(MaintenanceReported | no maintenance), then on P(Maintenance | no fault) and on
P(EquipmentFault). These are the values to replace first if real data becomes
available.

## Limitations

- The CPTs are assumptions, not learned from data.
- One network serves every room; the room profile changes only one prior.
- The estimate is static: change over time is Group 9's job.
- Evidence is Boolean only.
- Enumeration takes time exponential in the number of hidden variables; it is
  instant for 7 variables but would need variable elimination for a large network.

## Contribution record

| Member | Main contribution |
| --- | --- |
| Sameer Khaliqi | |
| | |
| | |
