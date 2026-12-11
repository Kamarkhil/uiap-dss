from copy import deepcopy
from math import isclose, isfinite
from time import perf_counter
import random

from shared.contract_validation import validate_request
from shared.contracts import (
    error_response, invalid_input_response, no_solution_response, success_response,
)

def dot_product(x, y):
    return sum(_x * _y for _x, _y in zip(x, y))


def extend(s, var, val):
    return {**s, var: val}


def probability(p: float) -> bool:
    return p > random.uniform(0.0, 1.0)

class ProbDist:
    def __init__(self, var_name='?', freq=None):
        self.prob = {}
        self.var_name = var_name
        self.values = []
        if freq:
            for (v, p) in freq.items():
                self[v] = p
            self.normalize()

    def __getitem__(self, val):
        try:
            return self.prob[val]
        except KeyError:
            return 0

    def __setitem__(self, val, p):
        if val not in self.values:
            self.values.append(val)
        self.prob[val] = p

    def normalize(self):
        total = sum(self.prob.values())
        if total == 0:
            raise ValueError('ProbDist.normalize: the probabilities sum to 0, '
                             'so they cannot be normalized')
        if total != 1:
            for val in self.prob:
                self.prob[val] /= total
        return self

    def show_approx(self, numfmt='{:.3g}'):
        return ', '.join([('{}: ' + numfmt).format(v, p) for (v, p) in sorted(self.prob.items())])

    def __repr__(self):
        return "P({})".format(self.var_name)


def event_values(event, variables):
    if isinstance(event, tuple) and len(event) == len(variables):
        return event
    else:
        return tuple([event[var] for var in variables])


class BayesNet:
    def __init__(self, node_specs=None):
        self.nodes = []
        self.variables = []
        node_specs = node_specs or []
        for node_spec in node_specs:
            self.add(node_spec)

    def add(self, node_spec):
        node = BayesNode(*node_spec)
        assert node.variable not in self.variables
        assert all((parent in self.variables) for parent in node.parents)
        self.nodes.append(node)
        self.variables.append(node.variable)
        for parent in node.parents:
            self.variable_node(parent).children.append(node)

    def variable_node(self, var):
        for n in self.nodes:
            if n.variable == var:
                return n
        raise Exception("No such variable: {}".format(var))

    def variable_values(self, var):
        return [True, False]

    def __repr__(self):
        return 'BayesNet({0!r})'.format(self.nodes)


class BayesNode:
    def __init__(self, X, parents, cpt):
        if isinstance(parents, str):
            parents = parents.split()
        if isinstance(cpt, (float, int)):
            cpt = {(): cpt}
        elif isinstance(cpt, dict):
            if cpt and isinstance(list(cpt.keys())[0], bool):
                cpt = {(v,): p for v, p in cpt.items()}

        assert isinstance(cpt, dict)
        for vs, p in cpt.items():
            assert isinstance(vs, tuple) and len(vs) == len(parents)
            assert all(isinstance(v, bool) for v in vs)
            assert 0 <= p <= 1

        self.variable = X
        self.parents = parents
        self.cpt = cpt
        self.children = []

    def p(self, value, event):
        assert isinstance(value, bool)
        ptrue = self.cpt[event_values(event, self.parents)]
        return ptrue if value else 1 - ptrue

    def sample(self, event):
        return probability(self.p(True, event))

    def __repr__(self):
        return repr((self.variable, ' '.join(self.parents)))


class DiscreteBayesNode:
    def __init__(self, X, parents, values, cpt):
        if isinstance(parents, str):
            parents = parents.split()
        self.variable = X
        self.parents = parents
        self.values = list(values)
        self.cpt = {}
        for key, dist in cpt.items():
            key = key if isinstance(key, tuple) else (key,)
            assert len(key) == len(self.parents)
            self.cpt[key] = dist if isinstance(dist, dict) else dict(zip(self.values, dist))
        self.children = []

    def p(self, value, event):
        return self.cpt[tuple(event[parent] for parent in self.parents)][value]

    def __repr__(self):
        return repr((self.variable, ' '.join(self.parents)))


def enumeration_ask(X, e, bn):
    Q = ProbDist(X)
    for xi in bn.variable_values(X):
        Q[xi] = 0 if X in e and e[X] != xi else enumerate_all(bn.variables, extend(e, X, xi), bn)
    return Q.normalize()


def enumerate_all(variables, e, bn):
    if not variables:
        return 1.0
    Y, rest = variables[0], variables[1:]
    Ynode = bn.variable_node(Y)
    if Y in e:
        return Ynode.p(e[Y], e) * enumerate_all(rest, e, bn)
    else:
        return sum(Ynode.p(y, e) * enumerate_all(rest, extend(e, Y, y), bn)
                   for y in bn.variable_values(Y))

def DTAgentProgram(belief_state):
    def program(percept):
        belief_state.observe(program.action, percept)
        program.action = max(belief_state.actions(), key=belief_state.expected_outcome_utility)
        return program.action

    program.action = None
    return program


class DecisionNetwork(BayesNet):
    def __init__(self, action, infer, actions=(True, False), utility=None, utility_parents=(),
                 node_specs=None):
        super(DecisionNetwork, self).__init__()
        self.action = action
        self.actions = list(actions)
        self.infer = infer
        self.utility = utility
        self.utility_parents = list(utility_parents)
        for node_spec in node_specs or []:
            self.add(node_spec)

    def add(self, node_spec):
        if isinstance(node_spec, DiscreteBayesNode):
            node = node_spec
        elif len(node_spec) == 4:
            node = DiscreteBayesNode(*node_spec)
        else:
            node = BayesNode(*node_spec)
        assert node.variable not in self.variables and node.variable != self.action
        assert all(parent == self.action or parent in self.variables for parent in node.parents)
        self.nodes.append(node)
        self.variables.append(node.variable)
        for parent in node.parents:
            if parent != self.action:
                self.variable_node(parent).children.append(node)

    def variable_values(self, var):
        if var == self.action:
            return self.actions
        return getattr(self.variable_node(var), 'values', [True, False])

    def get_utility(self, action, state):
        if self.utility is None:
            raise NotImplementedError
        return self.utility(action, state)

    def posterior(self, variables, evidence):
        if not variables:
            yield {}, 1.0
            return
        X, rest = variables[0], variables[1:]
        if X in evidence:
            dist = {evidence[X]: 1.0}
        else:
            dist = self.infer(X, evidence, self).prob
        for x, p in dist.items():
            if p > 0:
                for state, q in self.posterior(rest, extend(evidence, X, x)):
                    yield extend(state, X, x), p * q

    def get_expected_utility(self, action, evidence=None):
        e = extend(evidence or {}, self.action, action)
        return sum(p * self.get_utility(action, state) for state, p in self.posterior(self.utility_parents, e))

    def best_action(self, evidence=None):
        return max(self.actions, key=lambda a: self.get_expected_utility(a, evidence))

    def meu(self, evidence=None):
        return max(self.get_expected_utility(a, evidence) for a in self.actions)


MODULE_NAME = "group10_utility"


def _number(value, name):
    try:
        valid = type(value) in (int, float) and isfinite(value)
    except OverflowError:
        valid = False
    if not valid:
        raise ValueError(f"{name} must be a finite number (not a Boolean).")
    return value


def _unit_value(value, name):
    value = _number(value, name)
    if not 0 <= value <= 1:
        raise ValueError(f"{name} must be in [0, 1].")
    return value


def validate_weights(weights):
    if not isinstance(weights, dict) or not weights:
        raise ValueError("weights must be a non-empty dictionary.")
    for name, weight in weights.items():
        if not isinstance(name, str) or not name.strip():
            raise ValueError("Attribute names must be non-empty strings.")
        _unit_value(weight, f"weights.{name}")
    if not isclose(sum(weights.values()), 1.0, rel_tol=0, abs_tol=1e-9):
        raise ValueError("weights must sum to 1.")


def _validate_ranges(ranges, weights):
    if not isinstance(ranges, dict) or any(name not in weights for name in ranges):
        raise ValueError("attribute_ranges must map weighted attribute names to ranges.")
    for name, spec in ranges.items():
        if not isinstance(spec, dict) or set(spec) != {"min", "max", "direction"}:
            raise ValueError(f"Range for {name} requires min, max, direction.")
        low = _number(spec["min"], f"{name}.min")
        high = _number(spec["max"], f"{name}.max")
        if high <= low or not isfinite(high - low):
            raise ValueError(f"Range for {name} must have finite positive width.")
        if spec["direction"] not in ("benefit", "cost"):
            raise ValueError(f"Range direction for {name} must be benefit or cost.")


def normalize_attributes(attributes, weights, ranges):
    if not isinstance(attributes, dict):
        raise ValueError("attributes must be a dictionary.")
    normalized = {}
    for name in weights:
        if name not in attributes:
            raise ValueError(f"Missing weighted attribute: {name}.")
        value = _number(attributes[name], f"attributes.{name}")
        if name in ranges:
            spec = ranges[name]
            if not spec["min"] <= value <= spec["max"]:
                raise ValueError(f"Attribute {name} is outside its declared range.")
            value = (value - spec["min"]) / (spec["max"] - spec["min"])
            if spec["direction"] == "cost":
                value = 1 - value
        normalized[name] = _unit_value(value, f"normalized.{name}")
    return normalized


def calculate_utility(attributes, weights, ranges):
    normalized = normalize_attributes(attributes, weights, ranges)
    contributions = {name: weights[name] * normalized[name] for name in weights}
    utility = dot_product(list(weights.values()), [normalized[name] for name in weights])
    return utility, contributions


def _validate_constraints(constraints):
    if not isinstance(constraints, dict):
        raise ValueError("hard_constraints must be a dictionary.")
    for field, checks in constraints.items():
        if not isinstance(field, str) or not field.strip():
            raise ValueError("Constraint fields must be non-empty strings.")
        if (not isinstance(checks, dict) or not checks
                or set(checks) - {"min", "max", "equals", "contains_all"}):
            raise ValueError(f"Unsupported or empty hard constraint for {field}.")
        for bound in ("min", "max"):
            if bound in checks:
                _number(checks[bound], f"{field}.{bound}")
        if "min" in checks and "max" in checks and checks["min"] > checks["max"]:
            raise ValueError(f"Constraint min exceeds max for {field}.")
        if "contains_all" in checks and not isinstance(checks["contains_all"], list):
            raise ValueError(f"{field}.contains_all must be a list.")


def check_hard_constraints(option, constraints):
    facts = option.get("facts", {})
    rules = option.get("rule_evaluations", {})
    if not isinstance(facts, dict) or not isinstance(rules, dict):
        raise ValueError("facts and rule_evaluations must be dictionaries.")
    reasons = []
    for rule, verdict in rules.items():
        if verdict is not None and type(verdict) is not bool:
            raise ValueError(f"Rule {rule} must be True, False, or None (unknown).")
        if verdict is not True:
            reasons.append(f"Rule {rule}: {'unknown' if verdict is None else 'violated'}.")
    for field, checks in constraints.items():
        if field not in facts or facts[field] is None:
            reasons.append(f"Missing required fact: {field}.")
            continue
        value = facts[field]
        for operator, expected in checks.items():
            if operator in ("min", "max"):
                _number(value, f"facts.{field}")
                passed = value >= expected if operator == "min" else value <= expected
            elif operator == "contains_all":
                if not isinstance(value, list):
                    raise ValueError(f"facts.{field} must be a list.")
                passed = all(item in value for item in expected)
            else:
                passed = type(value) is type(expected) and value == expected
            if not passed:
                reasons.append(f"Hard constraint failed: {field} {operator} {expected!r}.")
    return reasons


def calculate_expected_utility(option, weights, ranges):
    utility, contributions = calculate_utility(option.get("attributes"), weights, ranges)
    estimates = {
        "group08_bayesian": "availability_probability",
        "group09_temporal": "next_availability_probability",
    }
    supplied = [source for source, field in estimates.items() if field in option]
    source = option.get("probability_source")
    outcomes = []
    if "outcomes" in option:
        if supplied or "probability_source" in option or "unavailable_utility" in option:
            raise ValueError("Use outcomes OR availability estimates, not both.")
        if not isinstance(option["outcomes"], list) or not option["outcomes"]:
            raise ValueError("outcomes must be a non-empty list.")
        for outcome in option["outcomes"]:
            if not isinstance(outcome, dict) or "probability" not in outcome:
                raise ValueError("Each outcome requires probability and attributes.")
            p = _unit_value(outcome["probability"], "outcome.probability")
            score, parts = calculate_utility(outcome.get("attributes"), weights, ranges)
            outcomes.append({"probability": p, "utility": score,
                             "attribute_contributions": parts})
        if not isclose(sum(o["probability"] for o in outcomes), 1, rel_tol=0, abs_tol=1e-9):
            raise ValueError("Outcome probabilities must sum to 1.")
        source = "explicit_outcomes"
    elif supplied or "probability_source" in option or "unavailable_utility" in option:
        for candidate in supplied:
            _unit_value(option[estimates[candidate]], estimates[candidate])
        if source is None and len(supplied) == 1:
            source = supplied[0]
        if not isinstance(source, str) or source not in supplied:
            raise ValueError("Select probability_source with an available G8/G9 estimate.")
        if "unavailable_utility" not in option:
            raise ValueError("Availability scoring requires an explicit unavailable_utility.")
        failure = _unit_value(option["unavailable_utility"], "unavailable_utility")
        p = option[estimates[source]]
        outcomes = [
            {"probability": p, "utility": utility, "attribute_contributions": contributions},
            {"probability": 1 - p, "utility": failure, "attribute_contributions": {}},
        ]
    else:
        source = "deterministic"
        outcomes = [{"probability": 1.0, "utility": utility,
                     "attribute_contributions": contributions}]
    expected = dot_product([o["probability"] for o in outcomes],
                           [o["utility"] for o in outcomes])
    terms = " + ".join(f"{o['probability']:.6g}*{o['utility']:.6g}" for o in outcomes)
    parts = ", ".join(f"{name}={value:.6g}" for name, value in contributions.items())
    return {
        "option_id": option["option_id"], "option": deepcopy(option),
        "utility": utility, "expected_utility": expected,
        "attribute_contributions": contributions, "outcomes": outcomes,
        "probability_source": source,
        "explanation": f"Weighted attribute contributions: {parts}. "
                       f"Expected utility ({source}): {terms} = {expected:.6g}.",
    }


def rank_options(payload):
    missing = {"options", "weights", "hard_constraints"} - payload.keys()
    if missing:
        raise ValueError(f"Missing payload fields: {', '.join(sorted(missing))}.")
    weights = payload["weights"]
    constraints = payload["hard_constraints"]
    ranges = payload.get("attribute_ranges", {})
    validate_weights(weights)
    _validate_constraints(constraints)
    _validate_ranges(ranges, weights)
    if not isinstance(payload["options"], list):
        raise ValueError("options must be a list.")
    ranked, rejected, seen = [], [], set()
    for option in payload["options"]:
        if not isinstance(option, dict):
            raise ValueError("Each option must be a dictionary.")
        option_id = option.get("option_id")
        if not isinstance(option_id, str) or not option_id.strip() or option_id in seen:
            raise ValueError("Each option_id must be a unique non-empty string.")
        seen.add(option_id)
        reasons = check_hard_constraints(option, constraints)
        if reasons:
            rejected.append({"option_id": option_id, "reasons": reasons})
            continue
        ranked.append(calculate_expected_utility(option, weights, ranges))
    ranked.sort(key=lambda row: (-row["expected_utility"], row["option_id"]))
    recommendation = ranked[0]["option_id"] if ranked else None
    explanation = (
        f"Recommended {recommendation}: highest expected utility "
        f"{ranked[0]['expected_utility']:.6g}. "
        "Equal utilities use ascending option_id. " + ranked[0]["explanation"]
        if ranked else "No feasible options remain after hard-constraint checks."
    )
    return {"ranked_options": ranked, "recommendation": recommendation,
            "rejected_options": rejected, "explanation": explanation}


def run(input_data: dict) -> dict:
    started = perf_counter()
    request_id = input_data.get("request_id") if isinstance(input_data, dict) else None
    if not isinstance(request_id, str) or not request_id.strip():
        request_id = None
    errors = validate_request(input_data)
    if errors:
        response = invalid_input_response(request_id, MODULE_NAME, "; ".join(errors))
    elif input_data["task"] != "rank_options":
        response = invalid_input_response(request_id, MODULE_NAME, "Expected task rank_options.")
    else:
        try:
            result = rank_options(input_data["payload"])
            builder = success_response if result["ranked_options"] else no_solution_response
            response = builder(request_id=request_id, module=MODULE_NAME,
                               result=result, explanation=result["explanation"])
        except ValueError as exc:
            response = invalid_input_response(request_id, MODULE_NAME, str(exc))
        except Exception as exc:
            response = error_response(request_id, MODULE_NAME, str(exc))
    response["metrics"]["runtime_ms"] = (perf_counter() - started) * 1000
    return response
