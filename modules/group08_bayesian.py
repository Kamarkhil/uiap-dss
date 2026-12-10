"""
Group 8 - Bayesian Reasoning for Uncertain Room Availability (Agent B).

Task:              estimate_availability
Required payload:  room_id (str), evidence (dict)              CONTRACTS.md, section 7
Optional payload:  method ("exact" | "likelihood_weighting" | "both"),
                   num_samples (int), seed (int), include_cpts (bool),
                   use_room_status (bool, default true)
Public interface:  run(input_data: dict) -> dict                 CONTRACTS.md, section 2

The module answers P(Available | evidence) for one room with a small discrete
Bayesian network. The answer comes from exact inference by enumeration, written
from first principles (no probability library is used). Likelihood-weighted
sampling is the optional extension and is compared with the exact answer.

All probabilities in DEFAULT_MODEL are SYNTHETIC ASSUMPTIONS chosen by Group 8
for the simulated university; they are not estimated from real data.

A probability is a degree of belief given the model and the evidence. It is
never a guarantee that the room is free.

Run from the project root:
    python -m modules.group08_bayesian --room R101 --evidence '{"maintenance_reported": true}'
    python -m modules.group08_bayesian --export      (rewrites data/group08_bayes_model.json)
"""
from __future__ import annotations

import copy
import itertools
import json
import random
import re
from pathlib import Path
from time import perf_counter
from typing import Any

from shared.contract_validation import validate_request
from shared.contracts import (
    error_response,
    invalid_input_response,
    no_solution_response,
    success_response,
)
from shared.loader import DataLoadingError, get_room, load_json

MODULE_NAME = "group08_bayesian"
TASK_NAME = "estimate_availability"
MODEL_VERSION = "1.0"
ESTIMATE_TYPE = "static_evidence_conditioned"
QUERY_VARIABLE = "Available"
TOLERANCE = 1e-9
ROUND = 6
DEFAULT_SAMPLES = 20_000
DEFAULT_SEED = 42
MODEL_FILE = Path(__file__).resolve().parents[1] / "data" / "group08_bayes_model.json"

INTEGRATION_NOTE = (
    "Static, evidence-conditioned estimate from Group 8's Bayesian network. "
    "Group 9's HMM forecast describes the same room, so the two estimates are "
    "NOT independent evidence: never multiply them together."
)


# ==========================================
# 1. The model: directed acyclic graph + conditional probability tables (CPTs)
# ==========================================

def _row(given: dict[str, bool], p_true: float) -> dict[str, Any]:
    """One CPT row: P(variable = true | given) and P(variable = false | given)."""
    return {"given": given, "true": p_true, "false": round(1.0 - p_true, 12)}


DEFAULT_MODEL: dict[str, Any] = {
    "model_version": MODEL_VERSION,
    "parameter_source": "synthetic_assumptions",
    "variables": {
        "ScheduledUse": {
            "description": "The timetable already has a class in this room for the slot.",
            "parents": [],
            "cpt": [_row({}, 0.35)],
        },
        "EquipmentFault": {
            "description": "Projector, computers or other equipment is faulty.",
            "parents": [],
            "cpt": [_row({}, 0.05)],
        },
        "UnexpectedEvent": {
            "description": "An unreported event (exam, meeting, visit) occupies the room.",
            "parents": [],
            "cpt": [_row({}, 0.08)],
        },
        "Maintenance": {
            "description": "Maintenance work is actually taking place.",
            "parents": ["EquipmentFault"],
            "cpt": [
                _row({"EquipmentFault": True}, 0.60),
                _row({"EquipmentFault": False}, 0.03),
            ],
        },
        "MaintenanceReported": {
            "description": "A maintenance notice has reached the system (a noisy report).",
            "parents": ["Maintenance"],
            "cpt": [
                _row({"Maintenance": True}, 0.85),
                _row({"Maintenance": False}, 0.02),
            ],
        },
        "Available": {
            "description": "The room can really be used for a new class in the slot.",
            "parents": ["ScheduledUse", "Maintenance", "UnexpectedEvent"],
            "cpt": [
                _row({"ScheduledUse": False, "Maintenance": False, "UnexpectedEvent": False}, 0.97),
                _row({"ScheduledUse": False, "Maintenance": False, "UnexpectedEvent": True}, 0.25),
                _row({"ScheduledUse": False, "Maintenance": True, "UnexpectedEvent": False}, 0.05),
                _row({"ScheduledUse": False, "Maintenance": True, "UnexpectedEvent": True}, 0.00),
                _row({"ScheduledUse": True, "Maintenance": False, "UnexpectedEvent": False}, 0.08),
                _row({"ScheduledUse": True, "Maintenance": False, "UnexpectedEvent": True}, 0.02),
                _row({"ScheduledUse": True, "Maintenance": True, "UnexpectedEvent": False}, 0.01),
                _row({"ScheduledUse": True, "Maintenance": True, "UnexpectedEvent": True}, 0.00),
            ],
        },
        "SensorOccupied": {
            "description": "The door/occupancy sensor reports the room as in use (noisy).",
            "parents": ["Available"],
            "cpt": [
                _row({"Available": True}, 0.07),
                _row({"Available": False}, 0.80),
            ],
        },
    },
}

# A room profile changes one root prior only; it is an assumption, not evidence.
ROOM_PROFILES: dict[str, dict[str, float]] = {
    "classroom": {"EquipmentFault": 0.05},
    "laboratory": {"EquipmentFault": 0.12},     # more equipment, more faults
}

# The "status" of a room in data/rooms.json turned into evidence.
# The shared dataset allows available, occupied and unavailable; the other
# words are accepted in case Group 6 reports them.
STATUS_EVIDENCE: dict[str, dict[str, bool]] = {
    "available": {},
    "occupied": {"ScheduledUse": True},
    "unavailable": {"Available": False},
    "maintenance": {"Maintenance": True},
    "under_maintenance": {"Maintenance": True},
    "faulty": {"EquipmentFault": True},
    "closed": {"Available": False},
}


# ==========================================
# 2. Errors (each has a short code that is copied into the response)
# ==========================================

class BayesError(Exception):
    code = "BAYES_ERROR"


class InvalidModelError(BayesError):
    code = "INVALID_MODEL"


class InvalidEvidenceError(BayesError):
    code = "INVALID_EVIDENCE"


class ContradictoryEvidenceError(InvalidEvidenceError):
    code = "CONTRADICTORY_EVIDENCE"


class ZeroProbabilityEvidenceError(BayesError):
    code = "ZERO_PROBABILITY_EVIDENCE"


class InvalidRequestError(BayesError):
    code = "INVALID_REQUEST"


class UnknownRoomError(InvalidRequestError):
    code = "UNKNOWN_ROOM"


# ==========================================
# 3. Bayesian network: validation, exact enumeration, sampling, checks
# ==========================================

class BayesianNetwork:
    """Discrete Bayesian network whose variables are all Boolean."""

    def __init__(self, spec: dict[str, Any]):
        if (not isinstance(spec, dict) or not isinstance(spec.get("variables"), dict)
                or not spec["variables"]):
            raise InvalidModelError("The model needs a non-empty 'variables' object.")
        self.spec = spec
        self.version = str(spec.get("model_version", MODEL_VERSION))
        self.parameter_source = str(spec.get("parameter_source", "unspecified"))
        self.parents: dict[str, tuple[str, ...]] = {}
        self.cpt: dict[str, dict[tuple[bool, ...], float]] = {}
        self._build_and_validate()
        self.order: list[str] = self._topological_order()
        self.lookups = 0            # CPT look-ups made by the last query (a metric)

    def _build_and_validate(self) -> None:
        """Check every parent exists and every CPT row is complete and sums to 1."""
        variables = self.spec["variables"]
        for name, node in variables.items():
            if not isinstance(node, dict):
                raise InvalidModelError(f"Variable '{name}' must be an object.")
            parents = tuple(node.get("parents", []))
            if len(set(parents)) != len(parents) or name in parents:
                raise InvalidModelError(f"Variable '{name}' has duplicate or self parents.")
            for parent in parents:
                if parent not in variables:
                    raise InvalidModelError(f"'{name}' has an undefined parent '{parent}'.")
            self.parents[name] = parents

            rows = node.get("cpt")
            if not isinstance(rows, list):
                raise InvalidModelError(f"Variable '{name}' has no CPT list.")
            table: dict[tuple[bool, ...], float] = {}
            for row in rows:
                given = row.get("given", {}) if isinstance(row, dict) else None
                if not isinstance(given, dict) or set(given) != set(parents):
                    raise InvalidModelError(
                        f"Each CPT row of '{name}' must condition on exactly {list(parents)}.")
                try:
                    p_true, p_false = float(row["true"]), float(row["false"])
                except (KeyError, TypeError, ValueError):
                    raise InvalidModelError(
                        f"CPT row of '{name}' needs numeric 'true' and 'false'.") from None
                if not (0.0 <= p_true <= 1.0 and 0.0 <= p_false <= 1.0):
                    raise InvalidModelError(f"CPT of '{name}' has a value outside [0, 1].")
                if abs(p_true + p_false - 1.0) > TOLERANCE:
                    raise InvalidModelError(
                        f"CPT row of '{name}' given {given} sums to "
                        f"{p_true + p_false:.6f}, not 1.")
                key = tuple(bool(given[p]) for p in parents)
                if key in table:
                    raise InvalidModelError(f"Duplicate CPT row in '{name}' for {given}.")
                table[key] = p_true
            if len(table) != 2 ** len(parents):
                raise InvalidModelError(
                    f"CPT of '{name}' has {len(table)} rows; {2 ** len(parents)} are needed.")
            self.cpt[name] = table

    def _topological_order(self) -> list[str]:
        """Kahn's algorithm. A variable left over means the graph has a cycle."""
        indegree = {v: len(p) for v, p in self.parents.items()}
        children: dict[str, list[str]] = {v: [] for v in self.parents}
        for child, parents in self.parents.items():
            for parent in parents:
                children[parent].append(child)
        ready = [v for v in self.parents if indegree[v] == 0]
        order: list[str] = []
        while ready:
            node = ready.pop(0)
            order.append(node)
            for child in children[node]:
                indegree[child] -= 1
                if indegree[child] == 0:
                    ready.append(child)
        if len(order) != len(self.parents):
            cyclic = sorted(set(self.parents) - set(order))
            raise InvalidModelError(f"The graph is not acyclic; the cycle involves {cyclic}.")
        return order

    @property
    def edges(self) -> list[list[str]]:
        return [[parent, child] for child in self.order for parent in self.parents[child]]

    def probability(self, var: str, value: bool, assignment: dict[str, bool]) -> float:
        """P(var = value | parents(var)), read from the CPT."""
        self.lookups += 1
        p_true = self.cpt[var][tuple(assignment[p] for p in self.parents[var])]
        return p_true if value else 1.0 - p_true

    def joint(self, assignment: dict[str, bool]) -> float:
        """Chain rule: P(x1, ..., xn) = product of P(xi | parents(Xi))."""
        result = 1.0
        for var in self.order:
            result *= self.probability(var, assignment[var], assignment)
        return result

    def check_evidence(self, evidence: dict[str, bool]) -> None:
        for var, value in evidence.items():
            if var not in self.parents:
                raise InvalidEvidenceError(f"Unknown evidence variable '{var}'.")
            if not isinstance(value, bool):
                raise InvalidEvidenceError(f"Evidence for '{var}' must be true or false.")

    # ---- exact inference by enumeration (AIMA ENUMERATION-ASK) ----------- #
    def _enumerate_all(self, variables: list[str], assignment: dict[str, bool]) -> float:
        """Sum the joint over every variable not fixed in the assignment."""
        if not variables:
            return 1.0
        first, rest = variables[0], variables[1:]
        if first in assignment:
            return (self.probability(first, assignment[first], assignment)
                    * self._enumerate_all(rest, assignment))
        total = 0.0
        for value in (True, False):
            assignment[first] = value
            total += (self.probability(first, value, assignment)
                      * self._enumerate_all(rest, assignment))
        del assignment[first]
        return total

    def evidence_probability(self, evidence: dict[str, bool]) -> float:
        """P(e): the probability of the evidence itself."""
        self.check_evidence(evidence)
        return self._enumerate_all(self.order, dict(evidence))

    def enumeration_ask(self, query: str, evidence: dict[str, bool] | None = None
                        ) -> dict[bool, float]:
        """Normalised posterior P(query | evidence)."""
        evidence = dict(evidence or {})
        if query not in self.parents:
            raise InvalidEvidenceError(f"Unknown query variable '{query}'.")
        self.check_evidence(evidence)
        self.lookups = 0
        unnormalised: dict[bool, float] = {}
        for value in (True, False):
            if query in evidence and evidence[query] != value:
                unnormalised[value] = 0.0
                continue
            unnormalised[value] = self._enumerate_all(self.order, {**evidence, query: value})
        total = unnormalised[True] + unnormalised[False]          # this is P(e)
        if total <= 0.0:
            raise ZeroProbabilityEvidenceError(
                "The evidence has probability 0 under the model, so no posterior "
                "exists (division by P(e) = 0).")
        return {value: p / total for value, p in unnormalised.items()}

    # ---- approximate inference: likelihood weighting (optional extension) -- #
    def likelihood_weighting(self, query: str, evidence: dict[str, bool] | None = None,
                             samples: int = DEFAULT_SAMPLES, seed: int = DEFAULT_SEED
                             ) -> dict[bool, float]:
        evidence = dict(evidence or {})
        if query not in self.parents:
            raise InvalidEvidenceError(f"Unknown query variable '{query}'.")
        self.check_evidence(evidence)
        if not isinstance(samples, int) or isinstance(samples, bool) or samples <= 0:
            raise InvalidRequestError("'num_samples' must be a positive integer.")
        if not isinstance(seed, int) or isinstance(seed, bool):
            raise InvalidRequestError("'seed' must be an integer.")
        rng = random.Random(seed)
        weights = {True: 0.0, False: 0.0}
        for _ in range(samples):
            weight, sample = 1.0, {}
            for var in self.order:
                p_true = self.cpt[var][tuple(sample[p] for p in self.parents[var])]
                if var in evidence:
                    sample[var] = evidence[var]
                    weight *= p_true if evidence[var] else 1.0 - p_true
                else:
                    sample[var] = rng.random() < p_true
            weights[sample[query]] += weight
        total = weights[True] + weights[False]
        if total <= 0.0:
            raise ZeroProbabilityEvidenceError(
                "Every sample received weight 0: the evidence is impossible "
                "(or too unlikely for this number of samples).")
        return {value: w / total for value, w in weights.items()}

    # ---- independent check: sum the full joint over all 2^n worlds -------- #
    def brute_force_ask(self, query: str, evidence: dict[str, bool] | None = None
                        ) -> dict[bool, float]:
        """Same question answered a different way: list every possible world,
        keep those that match the evidence and add up their joint probabilities."""
        evidence = dict(evidence or {})
        self.check_evidence(evidence)
        sums = {True: 0.0, False: 0.0}
        for values in itertools.product((True, False), repeat=len(self.order)):
            world = dict(zip(self.order, values))
            if all(world[v] == e for v, e in evidence.items()):
                sums[world[query]] += self.joint(world)
        total = sums[True] + sums[False]
        if total <= 0.0:
            raise ZeroProbabilityEvidenceError("The evidence has probability 0.")
        return {value: s / total for value, s in sums.items()}

    def total_probability(self) -> float:
        """Sum of the joint over all 2^n worlds; it must equal 1."""
        return sum(self.joint(dict(zip(self.order, values)))
                   for values in itertools.product((True, False), repeat=len(self.order)))

    def describe(self, include_cpts: bool = False) -> dict[str, Any]:
        details: dict[str, Any] = {
            "variables": list(self.order),
            "edges": self.edges,
            "query_variable": QUERY_VARIABLE,
            "parameter_source": self.parameter_source,
            "inference": "exact enumeration (Group 8's own implementation)",
        }
        if include_cpts:
            details["cpts"] = {v: self.spec["variables"][v]["cpt"] for v in self.order}
        return details


# ==========================================
# 4. Helpers: evidence names, room records, profiles, sensitivity
# ==========================================

def snake_case(name: str) -> str:
    """MaintenanceReported -> maintenance_reported"""
    return re.sub(r"(?<!^)(?=[A-Z])", "_", name).lower()


def _plain(key: Any) -> str:
    """maintenance_reported, MaintenanceReported and maintenance-reported all
    become 'maintenancereported', so callers may use either naming style."""
    return re.sub(r"[^a-z0-9]", "", str(key).lower())


def normalise_evidence(raw: Any, network: BayesianNetwork) -> dict[str, bool]:
    """Map the caller's evidence keys to network variables.
    A value of null (None) means 'not observed' and is ignored."""
    if not isinstance(raw, dict):
        raise InvalidEvidenceError("'evidence' must be an object (dictionary).")
    names = {_plain(v): v for v in network.order}
    evidence: dict[str, bool] = {}
    for key, value in raw.items():
        var = names.get(_plain(key))
        if var is None:
            raise InvalidEvidenceError(
                f"Unknown evidence variable '{key}'. Allowed: "
                f"{[snake_case(v) for v in network.order]}.")
        if value is None:
            continue
        if not isinstance(value, bool):
            raise InvalidEvidenceError(
                f"Evidence '{key}' must be true or false, received {value!r}.")
        if var in evidence and evidence[var] != value:
            raise ContradictoryEvidenceError(
                f"Contradictory evidence: '{snake_case(var)}' is given as both true "
                f"and false.")
        evidence[var] = value
    return evidence


def room_profile(room: dict[str, Any]) -> str:
    """'laboratory' for rooms with computers (or IDs starting with LAB)."""
    equipment = [str(item).lower() for item in room.get("equipment") or []]
    if "computers" in equipment or str(room.get("room_id", "")).upper().startswith("LAB"):
        return "laboratory"
    return "classroom"


def model_for_profile(profile: str, base: dict[str, Any] | None = None) -> dict[str, Any]:
    """A copy of the model with the root priors of the given room profile."""
    spec = copy.deepcopy(base or DEFAULT_MODEL)
    for var, p_true in ROOM_PROFILES.get(profile, {}).items():
        if var in spec["variables"] and not spec["variables"][var].get("parents"):
            spec["variables"][var]["cpt"] = [_row({}, p_true)]
    return spec


def find_room(room_id: str) -> dict[str, Any]:
    """The room record from the shared dataset (data/rooms.json)."""
    room = get_room(room_id, {"rooms": load_json("rooms.json")})
    if room is None:
        raise UnknownRoomError(
            f"Room '{room_id}' is not in data/rooms.json; no estimate is produced "
            f"for an unknown room.")
    return room


def sensitivity_analysis(spec: dict[str, Any], evidence: dict[str, bool] | None = None,
                         delta: float = 0.05, query: str = QUERY_VARIABLE
                         ) -> list[dict[str, Any]]:
    """Move each CPT entry by -delta and +delta (kept inside [0, 1]) and record
    how far P(query | evidence) moves. The largest swing comes first."""
    baseline = BayesianNetwork(spec).enumeration_ask(query, evidence)[True]
    rows = []
    for var, node in spec["variables"].items():
        for i, row in enumerate(node["cpt"]):
            outcomes = []
            for sign in (-1, 1):
                changed = copy.deepcopy(spec)
                p = min(1.0, max(0.0, row["true"] + sign * delta))
                changed["variables"][var]["cpt"][i] = _row(row["given"], p)
                try:
                    outcomes.append(
                        BayesianNetwork(changed).enumeration_ask(query, evidence)[True])
                except ZeroProbabilityEvidenceError:
                    outcomes.append(baseline)
            given = ", ".join(f"{k}={'T' if v else 'F'}" for k, v in row["given"].items())
            rows.append({
                "parameter": f"P({var}=T" + (f" | {given})" if given else ")"),
                "base_value": row["true"],
                "low": round(outcomes[0], ROUND),
                "high": round(outcomes[1], ROUND),
                "swing": round(abs(outcomes[1] - outcomes[0]), ROUND),
            })
    rows.sort(key=lambda r: (-r["swing"], r["parameter"]))
    return rows


# ==========================================
# 5. The estimate for one request
# ==========================================

def estimate(payload: dict[str, Any]) -> tuple[dict[str, Any], int]:
    """Validate the payload and compute the estimate. Returns (result, CPT look-ups)."""
    missing = [field for field in ("room_id", "evidence") if field not in payload]
    if missing:
        raise InvalidRequestError(f"Missing payload field(s): {', '.join(missing)}.")
    room_id = payload["room_id"]
    if not isinstance(room_id, str) or not room_id.strip():
        raise InvalidRequestError("'room_id' must be a non-empty string.")
    room_id = room_id.strip()
    use_room_status = payload.get("use_room_status", True)
    include_cpts = payload.get("include_cpts", False)
    if not isinstance(use_room_status, bool) or not isinstance(include_cpts, bool):
        raise InvalidRequestError("'use_room_status' and 'include_cpts' must be true or false.")
    method = payload.get("method", "exact")
    if method not in ("exact", "likelihood_weighting", "both"):
        raise InvalidRequestError("'method' must be 'exact', 'likelihood_weighting' or 'both'.")

    room = find_room(room_id)
    profile = room_profile(room)
    network = BayesianNetwork(model_for_profile(profile))
    evidence = normalise_evidence(payload["evidence"], network)
    warnings: list[str] = []

    # The room's status in the shared dataset is also evidence, unless the
    # caller already gave a value for that variable or switched this off.
    from_record: dict[str, bool] = {}
    status = str(room.get("status", "available")).strip().lower().replace(" ", "_")
    if use_room_status:
        implied = STATUS_EVIDENCE.get(status)
        if implied is None:
            implied = {}
            warnings.append(f"Room status '{status}' is not recognised and was ignored.")
        for var, value in implied.items():
            if var not in evidence:
                evidence[var] = value
                from_record[var] = value
            elif evidence[var] != value:
                warnings.append(
                    f"The request says {snake_case(var)}={str(evidence[var]).lower()}, but "
                    f"the room status '{status}' implies {str(value).lower()}; the "
                    f"request's value was used.")

    prior = network.enumeration_ask(QUERY_VARIABLE, {})[True]
    posterior = network.enumeration_ask(QUERY_VARIABLE, evidence)
    lookups = network.lookups
    p_evidence = network.evidence_probability(evidence) if evidence else 1.0

    result: dict[str, Any] = {
        "room_id": room_id,
        "probability_available": round(posterior[True], ROUND),
        "availability_probability": round(posterior[True], ROUND),   # field Group 10 reads
        "probability_unavailable": round(posterior[False], ROUND),
        "evidence": {snake_case(k): v for k, v in evidence.items()},
        "model_version": network.version,
        "prior_probability_available": round(prior, ROUND),
        "change_from_prior": round(posterior[True] - prior, ROUND),
        "evidence_probability": round(p_evidence, ROUND),
        "evidence_from_room_record": {snake_case(k): v for k, v in from_record.items()},
        "room_status": status,
        "room_profile": profile,
        "inference_method": "exact_enumeration",
        "estimate_type": ESTIMATE_TYPE,
        "probability_source": MODULE_NAME,
        "integration_note": INTEGRATION_NOTE,
        "model_details": network.describe(include_cpts),
        "warnings": warnings,
    }

    if method != "exact":
        samples = payload.get("num_samples", DEFAULT_SAMPLES)
        seed = payload.get("seed", DEFAULT_SEED)
        approx = network.likelihood_weighting(QUERY_VARIABLE, evidence, samples, seed)[True]
        result["approximate_inference"] = {
            "method": "likelihood_weighting",
            "probability_available": round(approx, ROUND),
            "num_samples": samples,
            "seed": seed,
            "absolute_error_vs_exact": round(abs(approx - posterior[True]), ROUND),
        }
    return result, lookups


def explain(result: dict[str, Any]) -> str:
    p, prior = result["probability_available"], result["prior_probability_available"]
    change = result["change_from_prior"]
    evidence = result["evidence"]
    given = ", ".join(f"{k}={str(v).lower()}" for k, v in evidence.items()) or "no evidence"
    if not evidence:
        movement = "No evidence was given, so this is the prior belief"
    elif abs(change) < 5e-7:
        movement = f"The evidence leaves the prior ({prior:.4f}) unchanged"
    else:
        direction = "raised" if change > 0 else "lowered"
        movement = f"The evidence {direction} the belief from the prior {prior:.4f} by {abs(change):.4f}"
    return (f"P(Available | {given}) = {p:.4f} for room {result['room_id']} "
            f"({result['room_profile']} profile), by exact enumeration over Bayesian network "
            f"v{result['model_version']}. {movement}. This is a degree of belief based on "
            f"synthetic CPTs, not a guarantee that the room is free.")


# ==========================================
# 6. Public interface (shared contract)
# ==========================================

def run(input_data: dict) -> dict:
    started = perf_counter()
    request_id = input_data.get("request_id") if isinstance(input_data, dict) else None
    if not isinstance(request_id, str) or not request_id.strip():
        request_id = None

    errors = validate_request(input_data)
    if errors:
        response = invalid_input_response(request_id, MODULE_NAME, "; ".join(errors))
    elif input_data["task"] != TASK_NAME:
        response = invalid_input_response(
            request_id, MODULE_NAME, f"Expected task {TASK_NAME}, received {input_data['task']}.")
    else:
        payload = input_data["payload"]
        try:
            result, lookups = estimate(payload)
            response = success_response(
                request_id=request_id, module=MODULE_NAME, result=result,
                explanation=explain(result),
                metrics={"cpt_lookups": lookups,
                         "network_variables": len(result["model_details"]["variables"])})
        except ZeroProbabilityEvidenceError as exc:
            response = no_solution_response(
                request_id=request_id, module=MODULE_NAME,
                explanation=("No posterior probability exists because the evidence is "
                             "impossible under the model (P(evidence) = 0)."),
                result={"room_id": payload.get("room_id"), "code": exc.code,
                        "reason": str(exc), "evidence": payload.get("evidence")})
        except BayesError as exc:
            response = invalid_input_response(request_id, MODULE_NAME, f"{exc.code}: {exc}")
        except DataLoadingError as exc:
            response = error_response(request_id, MODULE_NAME, f"DATA_LOADING_ERROR: {exc}")
        except Exception as exc:                            # unexpected failure
            response = error_response(
                request_id, MODULE_NAME, f"INTERNAL_ERROR: {type(exc).__name__}: {exc}")
    response["metrics"]["runtime_ms"] = round((perf_counter() - started) * 1000, 3)
    return response


# ==========================================
# 7. Model file (deliverable) and command line
# ==========================================

def model_document() -> dict[str, Any]:
    """Network structure and CPTs, as saved in data/group08_bayes_model.json."""
    network = BayesianNetwork(DEFAULT_MODEL)
    return {
        "model_version": MODEL_VERSION,
        "parameter_source": DEFAULT_MODEL["parameter_source"],
        "note": "All values are synthetic assumptions for the simulated university.",
        "query_variable": QUERY_VARIABLE,
        "topological_order": network.order,
        "edges": network.edges,
        "variables": DEFAULT_MODEL["variables"],
        "room_profiles": ROOM_PROFILES,
        "status_evidence": STATUS_EVIDENCE,
    }


def export_model(path: str | Path = MODEL_FILE) -> Path:
    path = Path(path)
    path.write_text(json.dumps(model_document(), indent=2) + "\n", encoding="utf-8")
    return path


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Group 8 - room availability estimate")
    parser.add_argument("--room", default="R101")
    parser.add_argument("--evidence", default="{}",
                        help='JSON, e.g. {"maintenance_reported": true}')
    parser.add_argument("--method", default="exact",
                        choices=["exact", "likelihood_weighting", "both"])
    parser.add_argument("--export", action="store_true",
                        help="rewrite data/group08_bayes_model.json and stop")
    args = parser.parse_args()
    if args.export:
        print(f"Model written to {export_model()}")
    else:
        print(json.dumps(run({
            "request_id": "G8-CLI-001",
            "task": TASK_NAME,
            "payload": {"room_id": args.room, "evidence": json.loads(args.evidence),
                        "method": args.method},
            "context": {"dataset_version": "1.0", "simulation": True},
        }), indent=2))
