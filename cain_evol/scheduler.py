"""Fixed-look paired inference and a non-executing development scheduler."""
from dataclasses import dataclass
from math import comb, log, sqrt
from statistics import mean, stdev

from .contracts import identifier, require, units


def holm(values):
    n, corrected, carry = len(values), {}, 0.0
    for i, (name, p) in enumerate(sorted(values.items(), key=lambda row: (row[1], row[0]))):
        require(type(p) in (float, int) and 0 <= p <= 1, "invalid p-value")
        carry = max(carry, min(1.0, (n - i) * p))
        corrected[name] = carry
    return corrected


def paired(baseline, candidate, seeds, bound, alpha):
    require(set(baseline) == set(candidate) == set(seeds), "missing, extra or selected seed")
    require(all(type(x) is int and 0 <= x <= bound
                for table in (baseline, candidate) for x in table.values()), "invalid bounded outcome")
    ds = [(candidate[s] - baseline[s]) / bound for s in seeds]
    n, avg = len(ds), mean(ds)
    win = sum(d > 0 for d in ds)
    loss = sum(d < 0 for d in ds)
    effective = win + loss
    # One-sided exact sign test for benefit; ties are excluded from this test only.
    p = sum(comb(effective, k) for k in range(win, effective + 1)) / (2**effective)
    radius = sqrt(2 * log(2 / alpha) / n)
    sd = stdev(ds)
    return {"n": n, "seed_deltas": dict(zip(seeds, ds, strict=True)), "mean": avg,
            "interval": (max(-1.0, avg - radius), min(1.0, avg + radius)),
            "dz": avg / sd if sd else None, "p": p, "wins": win, "losses": loss,
            "ties": n - effective}


@dataclass(frozen=True, slots=True)
class Stage:
    label: str
    seeds: tuple
    units_per_seed: int
    keep: int

    def __post_init__(self):
        require(self.label in ("static", "synthetic", "development", "confirmation", "sealed")
                and type(self.seeds) is tuple and 2 <= len(self.seeds) <= 256
                and all(type(s) is int and 0 <= s <= 2**32 - 1 for s in self.seeds)
                and len(set(self.seeds)) == len(self.seeds)
                and units(self.units_per_seed) and units(self.keep), "invalid frozen stage")


@dataclass(frozen=True, slots=True)
class Schedule:
    stages: tuple
    maximum_units: int
    minimum_seeds: int
    practical_delta: float

    def __post_init__(self):
        labels = ("static", "synthetic", "development", "confirmation", "sealed")
        require(type(self.stages) is tuple and self.stages and all(type(s) is Stage for s in self.stages)
                and units(self.maximum_units) and type(self.minimum_seeds) is int
                and 2 <= self.minimum_seeds <= 256 and type(self.practical_delta) in (int, float)
                and 0 < self.practical_delta <= 1, "invalid scheduler policy")
        seq = [labels.index(s.label) for s in self.stages]
        seeds = [seed for s in self.stages for seed in s.seeds]
        require(seq == sorted(set(seq)) and len(seeds) == len(set(seeds))
                and all(len(s.seeds) >= self.minimum_seeds for s in self.stages)
                and all(a.keep >= b.keep and a.units_per_seed <= b.units_per_seed
                        for a, b in zip(self.stages, self.stages[1:])), "invalid stage progression")


def evaluate_mock_schedule(plan, baseline, challengers, observations, bound=1000):
    require(identifier(baseline) and type(challengers) is tuple and 1 <= len(challengers) <= 64
            and len(set(challengers)) == len(challengers)
            and all(identifier(x) and x != baseline for x in challengers)
            and type(bound) is int and 1 <= bound <= 10**6, "invalid comparison arms or metric")
    require(all(s.label not in ("confirmation", "sealed") for s in plan.stages),
            "confirmation and sealed evaluation are unavailable")
    require(set(observations) <= {s.label for s in plan.stages}, "unplanned look")
    survivors, spent, history = challengers, 0, []
    for stage in plan.stages:
        require(stage.label in observations, "missing required look")
        block = observations[stage.label]
        require(set(block) == {baseline, *survivors}, "unplanned or missing arm")
        costs, values = {}, {}
        for arm, rows in block.items():
            require(set(rows) == set(stage.seeds), "unplanned or missing seed")
            values[arm] = {}
            for seed, row in rows.items():
                require(type(row) is tuple and len(row) == 2 and type(row[1]) is int
                        and row[1] == stage.units_per_seed, "compute not matched to frozen stage")
                values[arm][seed] = row[0]
            costs[arm] = len(rows) * stage.units_per_seed
        spent += sum(costs.values())
        require(spent <= plan.maximum_units, "total budget exceeded")
        comparisons = {arm: paired(values[baseline], values[arm], stage.seeds, bound,
                                   0.05 / (len(challengers) * len(plan.stages))) for arm in survivors}
        corrected = holm({arm: c["p"] for arm, c in comparisons.items()})
        ranked = sorted(survivors, key=lambda a: (-comparisons[a]["mean"], a))
        kept = tuple(a for a in ranked if comparisons[a]["mean"] >= plan.practical_delta)[
            :min(stage.keep, max(1, len(ranked) // 2))]
        history.append({"stage": stage.label, "compared": comparisons, "holm": corrected, "spent": spent,
                        "kept": kept, "rejected": [a for a in ranked if a not in kept],
                        "claim": "DEVELOPMENT_ONLY"})
        survivors = kept
        if not survivors:
            require(len(observations) == len(history), "stopped: no later observations permitted")
            break
    return history
