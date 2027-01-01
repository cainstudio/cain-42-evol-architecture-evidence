# Compositional discovery

`compose` checks well-formed scope, frozen-catalog identity, dependency and
data cycles, reachable output, input/argument compatibility, domain and
resource bounds. `discover_linear` expands unary-compatible chains
breadth-first in digest order until its prospective attempt/depth limit;
it records rejected extensions and deduplicates results by canonical shape.
The general validator accepts manually specified multi-input DAGs. The
enumerator does not synthesize new atomic operations or enumerate all DAGs.

The result may identify atomic reuse, known structural reuse, modification of
a supplied parent shape, or a new composition shape relative to a supplied
catalog/history. New shapes are not globally novel algorithms. Attested
downstream benefit needs a separately authorized independent evaluation;
every static result says `NOT_TESTED` for performance.
