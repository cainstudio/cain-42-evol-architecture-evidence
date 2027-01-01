"""Deterministic static composition over frozen, declarative component data."""
from collections import deque
from dataclasses import asdict, dataclass

from .contracts import digest, hexhash, identifier, require, text, units


def names(values, allow_empty=True):
    return type(values) is tuple and (values or allow_empty) and all(identifier(x) for x in values) \
        and len(values) == len(set(values))


def facts(values):
    return type(values) is tuple and all(type(x) is tuple and len(x) == 2 and
           identifier(x[0]) and identifier(x[1]) for x in values) \
        and len({k for k, _ in values}) == len(values)


@dataclass(frozen=True, slots=True)
class Component:
    name: str
    version: str
    input_types: tuple
    output_type: str
    requires: tuple
    ensures: tuple
    dependencies: tuple
    work: int
    memory: int
    complexity: str
    provenance: str
    domains: tuple
    failure_modes: tuple
    semantic_id: str

    def __post_init__(self):
        require(all(identifier(x) for x in (self.name, self.version, self.output_type))
                and type(self.input_types) is tuple and all(identifier(x) for x in self.input_types)
                and facts(self.requires) and facts(self.ensures) and units(self.work)
                and units(self.memory) and text(self.complexity)
                and hexhash(self.provenance) and hexhash(self.semantic_id), "invalid component or provenance")
        require(type(self.dependencies) is tuple and all(hexhash(x) for x in self.dependencies)
                and len(set(self.dependencies)) == len(self.dependencies)
                and names(self.domains, False) and names(self.failure_modes), "invalid dependencies or applicability")

    @property
    def identity(self):
        return digest(asdict(self))

    @property
    def release(self):
        return f"{self.name}:{self.version}"


@dataclass(frozen=True, slots=True)
class Catalog:
    components: tuple
    # Explicit release bindings allow dependency cycles to be rejected before use.
    bindings: tuple = ()

    def __post_init__(self):
        self.validate()

    def validate(self):
        require(type(self.components) is tuple and 0 < len(self.components) <= 256
                and all(type(c) is Component for c in self.components)
                and type(self.bindings) is tuple, "invalid frozen catalog")
        index = {c.identity: c for c in self.components}
        releases = {c.release: c.identity for c in self.components}
        require(len(index) == len(releases) == len({c.semantic_id for c in self.components})
                == len(self.components), "duplicate abstraction or release")
        edges = {c.identity: set(c.dependencies) for c in self.components}
        require(all(v <= index.keys() for v in edges.values()), "missing dependency")
        for binding in self.bindings:
            require(type(binding) is tuple and len(binding) == 2 and
                    all(type(x) is str and x in releases for x in binding), "missing dependency release")
            child, parent = (releases[x] for x in binding)
            require(parent not in edges[child], "duplicate dependency")
            edges[child].add(parent)
        order = topological(edges)
        return index, edges, order

    @property
    def identity(self):
        return digest({"components": sorted(c.identity for c in self.components),
                       "bindings": sorted(self.bindings)})


def topological(edges):
    pending = {node: set(deps) for node, deps in edges.items()}
    order = []
    while pending:
        ready = sorted(node for node, deps in pending.items() if not deps)
        require(ready, "cyclic dependency")
        order.extend(ready)
        for node in ready:
            del pending[node]
        for deps in pending.values():
            deps.difference_update(ready)
    return order


@dataclass(frozen=True, slots=True)
class Node:
    id: str
    component: str
    inputs: tuple

    def __post_init__(self):
        require(identifier(self.id) and hexhash(self.component) and type(self.inputs) is tuple
                and all(identifier(ref) for ref in self.inputs), "invalid node")


def compose(catalog, expected_catalog, *, inputs, steps, output, given, domain, budget, memory,
            prior_shapes=(), parent_shape=None):
    require(type(catalog) is Catalog and catalog.identity == expected_catalog, "catalog pin mismatch")
    require(facts(inputs) and facts(given) and identifier(domain) and units(budget) and units(memory),
            "invalid inputs, facts or budget")
    require(type(steps) is tuple and 0 < len(steps) <= 256 and all(type(n) is Node for n in steps)
            and type(prior_shapes) is tuple and all(hexhash(x) for x in prior_shapes)
            and (parent_shape is None or hexhash(parent_shape)), "invalid graph")
    known, nodes, types = catalog.validate(), {n.id: n for n in steps}, dict(inputs)
    index, dependencies, _ = known
    require(len(nodes) == len(steps) and not (nodes.keys() & types.keys()) and output in nodes,
            "ambiguous node identity or output")
    require(all(n.component in index and set(n.inputs) <= (nodes.keys() | types.keys()) for n in steps),
            "missing component or input")
    edges = {n.id: set(n.inputs) & nodes.keys() for n in steps}
    order = topological(edges)
    active = {output}
    for ref in reversed(order):
        if ref in active:
            active.update(edges[ref])
    require(active == nodes.keys(), "dead nodes are not permitted")
    work, ram, available = 0, 0, dict(given)
    component_depth = {}
    context = {k: digest(("input", k, v)) for k, v in inputs}
    path_facts = {k: dict(given) for k, _ in inputs}
    for ref in order:
        node = nodes[ref]
        c = index[node.component]
        require(domain in c.domains and tuple(types[v] for v in node.inputs) == c.input_types,
                "domain or type mismatch")
        inherited = dict(given)
        for upstream in node.inputs:
            inherited.update(path_facts[upstream])
        require(all(inherited.get(k) == v for k, v in c.requires), "unsatisfied precondition")
        for k, v in c.ensures:
            require(k not in available or available[k] == v, "contradictory postcondition")
            available[k] = v
            inherited[k] = v
        closure, pending = set(), [c.identity]
        while pending:
            dep = pending.pop()
            if dep not in closure:
                closure.add(dep)
                pending.extend(dependencies[dep])
        require(all(domain in index[d].domains for d in closure), "dependency domain mismatch")
        work += sum(index[d].work for d in closure)
        ram += sum(index[d].memory for d in closure)
        require(work <= budget and ram <= memory, "resource budget exceeded")
        types[ref] = c.output_type
        context[ref] = digest((c.semantic_id, [context[v] for v in node.inputs]))
        path_facts[ref] = inherited
        component_depth[ref] = sorted(closure)
    shape = context[output]
    kind = ("REUSED" if shape in prior_shapes or shape == parent_shape else "MODIFIED_STRUCTURE"
            if parent_shape else "NEW_COMPOSITION_STRUCTURE" if len(steps) > 1 else "ATOMIC_REUSE")
    record = {"catalog": expected_catalog, "inputs": sorted(inputs), "domain": domain,
              "given": sorted(given), "nodes": [asdict(nodes[k]) for k in order], "output": output,
              "output_type": types[output], "shape": shape, "classification": kind,
              "postconditions": sorted(available.items()), "closures": component_depth,
              "work": work, "memory_upper_bound": ram, "performance": "NOT_TESTED"}
    return record | {"sha256": digest(record)}


def discover_linear(catalog, expected_catalog, *, input_type, goal, given, domain, budget, memory,
                    max_depth=4, max_attempts=64, prior_shapes=()):
    """Breadth-first static discovery; explicit cap, no execution or performance ranking."""
    require(type(catalog) is Catalog and catalog.identity == expected_catalog
            and identifier(input_type) and identifier(goal) and identifier(domain)
            and facts(given) and units(budget) and units(memory)
            and type(max_depth) is int and 1 <= max_depth <= 16
            and type(max_attempts) is int and 1 <= max_attempts <= 4096,
            "invalid discovery scope")
    queue = deque([("source", input_type, ())])
    by_type = {}
    for c in sorted(catalog.components, key=lambda v: v.identity):
        if len(c.input_types) == 1 and domain in c.domains:
            by_type.setdefault(c.input_types[0], []).append(c)
    checked, found, failures, truncated = 0, {}, {}, False
    while queue and not truncated:
        parent, kind, prefix = queue.popleft()
        if len(prefix) >= max_depth:
            continue
        for c in by_type.get(kind, []):
            if checked == max_attempts:
                truncated = True
                break
            checked += 1
            node = Node(f"step-{len(prefix) + 1}", c.identity, (parent,))
            steps = (*prefix, node)
            try:
                result = compose(catalog, expected_catalog, inputs=(("source", input_type),),
                                 steps=steps, output=node.id, given=given, domain=domain, budget=budget,
                                 memory=memory, prior_shapes=prior_shapes)
            except ValueError as exc:
                failures[str(exc)] = failures.get(str(exc), 0) + 1
                continue
            if c.output_type == goal:
                found.setdefault(result["shape"], result)
            else:
                queue.append((node.id, c.output_type, steps))
    return {"catalog": expected_catalog, "attempted": checked, "cap_reached": truncated,
            "max_depth": max_depth, "max_attempts": max_attempts, "rejected": failures,
            "structures": [found[k] for k in sorted(found)], "performance": "NOT_TESTED"}
