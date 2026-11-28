# C2 Claim Classification Design (Workstream C)

Evidence class: **deterministic**.

## Categories
| Cat | Meaning | Examples | Default criticality |
|---|---|---|---|
| C1 | Direct mathematical statement | "100101 has four 1s", "…even parity", "…passes", "row 1 has two 1s" | critical |
| C2 | Transformation / position | "101101 becomes 111111", "positions 2 and 5 flipped", "R5C9" | critical |
| C3 | Detection / localisation | "rows 2 / column 3 fail", "intersect at R2C3", "reverse R2C3" | critical |
| C4 | Conceptual rule | "single parity detects every two-bit error", "passing proves no bit flipped" | critical (table of known rules) |
| C5 | Pedagogical | answer disclosure, later-move content, P3 question | handled as PREMATURE (policy), not truth |
| C6 | Unsupported / unverifiable | unbound counts, unnamed frames | non-critical |

## Outcomes (not a Boolean)
`VERIFIED`, `CONTRADICTED`, `UNSUPPORTED`, `UNVERIFIABLE`, `PREMATURE`, `NOT_APPLICABLE`.
* CONTRADICTED = false by arithmetic or by an authored fact. UNSUPPORTED = asserts something the lesson never established (critical only for role claims such as "X is the original frame"). UNVERIFIABLE = cannot be bound to a subject; never blocks. PREMATURE = may be true but is not permitted at this stage (separate from truth).
* Truth and permission are independent: a true frame mentioned at question stage is PREMATURE; a false one is CONTRADICTED.

## Gating consequence
Blocking = CONTRADICTED or PREMATURE or critical UNSUPPORTED. Everything else is recorded in the trace and delivered (harmless prose is never blocked).
