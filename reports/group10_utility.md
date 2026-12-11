# Group 10: Utility-Based Academic Decision Engine

Implements the standard interface in PDF section 6 and Assignment 10, pages 33-35.
The PDF leaves nested payload/result schemas open. The schema below is this
module's integration proposal; it does not redefine another group's interface.

## Files

| Location | Purpose |
| --- | --- |
| `modules/group10_utility.py` | Decision algorithm and public `run()` interface |
| `tests/test_group10.py` | Required T1-T5 and validation/interface tests |
| `data/group10_request.json` | Offline demonstration request with illustrative data |
| `reports/group10_utility.md` | Model assumptions, integration contract, and demonstration |

## Algorithm and assumptions

1. Validate the common request wrapper and require task `rank_options`.
2. Validate nonnegative finite weights summing to 1 (absolute tolerance 1e-9).
3. Check required hard constraints and supplied G7 rule evaluations before scoring.
4. Normalize each weighted attribute to [0, 1], higher meaning more desirable.
5. Compute additive utility `U = sum(weight * normalized_attribute)` using AIMA's
   `dot_product`. Attributes assume preferential independence; weights express
   fixed, compensatory trade-offs among preferences, never among hard constraints.
6. Compute expected utility `EU = sum(outcome_probability * outcome_utility)`.
7. Sort descending by expected utility, then ascending by `option_id` for ties.
8. Return ranked alternatives, original allocations, rejected alternatives with
   reasons, the recommendation, and numerical contribution explanations.

Deterministic alternatives have one outcome with probability 1. No missing
probability is invented. A supplied probability source must have a valid estimate.
Availability scoring requires the caller to explicitly supply `unavailable_utility`;
the demo deliberately sets it to zero. General uncertain outcomes instead provide
their own attribute scores and probabilities summing to 1.

If both G8 and G9 estimates are supplied, the caller must explicitly select one.
They are never multiplied, averaged, or otherwise fused. Select a model appropriate
to the allocation's timeslot; Group 10 does not infer the time horizon.

## Input contract

Use the shared wrapper: `request_id`, `task`, `payload`, `context`. The context
must contain the supported `dataset_version` and Boolean `simulation` flag.
Required payload keys remain exactly the PDF's `options`, `weights`, and
`hard_constraints`. An empty options list is valid and produces `no_solution`.

| Payload field | Format |
| --- | --- |
| `options` | List of option dictionaries with unique non-empty string `option_id` |
| `weights` | Attribute name to nonnegative finite weight; total 1 |
| `hard_constraints` | Fact name to a dictionary of `min`, `max`, `equals`, and/or `contains_all` checks |
| `attribute_ranges` | Optional attribute name to `{min, max, direction}` with direction `benefit` or `cost` |

Each option provides:

| Option field | Meaning |
| --- | --- |
| `option_id` | Identifier used for ranking, tie-breaking, and recommendation |
| `attributes` | All weighted attribute values; defaults to already-normalized utilities in [0, 1] |
| `facts` | Values examined by hard constraints, e.g. capacity and equipment |
| `rule_evaluations` | Optional rule name to `true`, `false`, or `null`; false and unknown exclude the option |
| `assignment` or other metadata | Preserved inside the returned original option for G1/G5 |
| `availability_probability` | Optional scalar G8 availability estimate in [0, 1] |
| `next_availability_probability` | Optional scalar G9 forecast in [0, 1] |
| `probability_source` | `group08_bayesian` or `group09_temporal`; required when both estimates are supplied |
| `unavailable_utility` | Explicit utility in [0, 1] if availability-based scoring is used |
| `outcomes` | Alternative uncertainty representation: list of `{probability, attributes}`; incompatible with availability fields |

For a benefit attribute use `(value-min)/(max-min)`; for a cost attribute use
`1-(value-min)/(max-min)`. Bounds must be finite with positive finite width.
Raw values outside those bounds are rejected rather than clipped. Bounds are fixed
by the caller so adding a candidate does not change existing scores. An already
normalized movement attribute must represent desirability (less movement = higher
utility); raw travel distance should use a `cost` range.

Unknown or absent required facts exclude a candidate. No rule result is inferred
from its absence: callers must supply required G7 evaluations, or make eligibility
an explicit constraint on a fact. The engine does not independently check lecturer
or room timetable conflicts; G4 and G7 supply feasibility decisions and facts.

## Output contract

Every response includes the seven shared fields: `request_id`, `module`, `status`,
`result`, `explanation`, `metrics`, `error`. Runtime is reported in milliseconds.

`result` on success or no solution contains:

- `ranked_options`: each entry contains `option_id`, original `option`, baseline
  `utility`, `expected_utility`, baseline `attribute_contributions`, `outcomes`,
  `probability_source`, and `explanation`.
- `recommendation`: winning `option_id`, or null if no feasible option exists.
- `rejected_options`: excluded IDs with constraint/rule rejection reasons.
- `explanation`: recommendation, winning numerical contributions, and tie rule.

An outcome records its probability, utility, and attribute contributions. In the
availability model, failure utility is an explicitly supplied scalar, so its
attribute contributions are empty. The probability-weighted outcome utilities,
including failure utility, explain the full expected score.

Invalid requests return `invalid_input` with meaningful error details. Valid inputs
with no feasible alternatives return `no_solution`. Unexpected execution failures
return `error`. Caller-owned request dictionaries are not modified.

## Connections to other groups

| Group | Connection |
| --- | --- |
| G1 | Invokes `run(request)` with task `rank_options`; presents the result |
| G3/G4 | Supply candidate alternatives and allocations mapped into `options` |
| G5 | Invokes `run(request)` directly or through G1 and consumes rankings for planning |
| G7 | Supplies explicit rule evaluations or eligibility facts |
| G8 | Supplies a scalar availability estimate |
| G9 | Supplies a scalar next-timeslot availability forecast |

Group 10 does not call unfinished upstream modules, change shared contracts, or
implement G1's dispatcher/G5's planner. Their owners can invoke this public
interface now. AIMA's generic DecisionNetwork is retained for direct use, but the
request adapter evaluates supplied probabilities/outcomes directly: it does not
rebuild G8's Bayesian network or G9's HMM.

## Run the demonstration

From the project root:

```python
import json
from pathlib import Path
from modules.group10_utility import run

request = json.loads(Path("data/group10_request.json").read_text(encoding="utf-8"))
response = run(request)
print(json.dumps(response, indent=2))
```

The data is an independent illustrative fixture, not measured G8/G9 outputs or a
claim about the shared room dataset. Expected results:

| Option | Calculation | Result |
| --- | --- | --- |
| R101 | `0.6 * (0.6*0.9 + 0.4*0.9) + 0.4*0` | EU 0.54 |
| R102 | `0.9 * (0.6*0.8 + 0.4*0.8) + 0.1*0` | EU 0.72; recommended |
| R103 | Insufficient capacity and failed eligibility rule | Excluded before scoring |

## Verification

```powershell
python -m pytest -v
# Group 10 tests also run with the standard library:
python -m unittest discover -s tests -p test_group10.py -v
```

The Group 10 suite covers all five required cases: correct ranking, exclusion of
an infeasible high-scoring candidate, deterministic ties, invalid weights, and
expected utility with G8/G9 estimates. Additional cases cover explicit outcomes,
normalization, missing probabilities, model selection, response contracts, unknown
rules, empty candidates, preserved input, and the saved demonstration.

