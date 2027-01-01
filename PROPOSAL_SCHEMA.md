# Proposal schema

`Proposal.parse` requires exactly these JSON mapping fields:

| Group | Fields |
| --- | --- |
| Identity and lineage | `candidate`, `parent`, `source_hash`, `proposal_hash` |
| Change and expected outcome | `diff`, `family`, `intended_change`, `hypothesis`, `estimated_units` |
| Provenance | `dependencies` (list of pinned names/versions), `provenance`, `generator`, `version`, `timestamp` (UTC whole seconds) |

SHA-256 identities use lowercase hex. `proposal_hash` covers canonical
sorted, compact, ASCII-escaped JSON with that field removed. `source_hash`
covers opaque bytes, compared on submission and mock receipt admission.
This does not prove an applied tree matches a proposed patch.

Only strict unified text sections under `algorithms/**/*.py` are accepted:
matching `--- a/path` / `+++ b/path` or addition from `/dev/null` with
consistent hunk ranges. Renames, deletions, modes, binary patches, traversal,
non-normalized paths and changes to evaluation/governance paths are not
supported. Files are not created or patched. Provider integrations must
translate their output to this format independently. A claimed generator
name is provenance text, not an authenticated proposer account.
