"""Pure mathematical oracle for the C4 V2 generalized-parity assessment (Stage 1).

Scope
-----
Deterministic set and parity arithmetic only. No database, web, Judge, provider or scoring logic lives here,
and no assessment data is embedded: every system, group, added group and corruption is supplied by the caller
(later, by the validated bank). Element decisions (P1ok, G, C, E1, E2), score computation and review holds belong
to the contract Judge layer, which consumes these results.

Model
-----
* A *checking system* is an ordered list of position labels (for C4: P1-P7), the sent sequence of 0/1 values and
  named groups (G1-G3) whose members are positions. A system is valid only if every group passes as sent.
* A group passes when its positions hold an even number of 1s. Flipping a set of positions changes a group's
  result exactly when the group contains an odd number of the flipped positions; ``bitwise_group_results``
  recomputes the same result from the received bits so the two methods can be cross-checked.
* A corruption is *detected* when at least one group fails and *undetected* when every group passes.
* The *added group* (G4) consists of existing positions plus one extra position (P8) that belongs only to it.
  P8 is set so that the added group passes as sent and P8 never flips, so a flip set containing P8 is invalid.

Invariants
----------
* Flip sets are sets: labels must be strings naming known positions, with no duplicates. Order never matters.
* The empty flip set is a legal input (nothing changes; it is undetected) but never a valid construction.
* Low-level functions raise ``C4OracleError`` on malformed input; the construction validators never raise for
  learner-supplied flips and report every problem as a stable reason code instead.
"""
from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations
from typing import Iterable, Literal, Mapping, Optional, Sequence

MAX_ENUMERATION_POSITIONS = 16      # 2^16 subsets: a guard, far above the 7 positions C4 uses

# Construction reason codes (stable strings, consumed by later stages).
INVALID_POSITION = "invalid_position"
DUPLICATE_POSITION = "duplicate_position"
CONTAINS_EXTRA_POSITION = "contains_extra_position"
EMPTY = "empty"
EVEN_SIZE = "even_size"
DETECTED_BY_ORIGINAL_GROUPS = "detected_by_original_groups"
DETECTED_BY_ADDED_GROUP = "detected_by_added_group"
SAME_AS_PART1 = "same_as_part1"
SAME_AS_PART3 = "same_as_part3"

Justification = Literal["not_supplied", "consistent", "inconsistent"]


class C4OracleError(ValueError):
    """Malformed system definition or flip set."""


# --------------------------------------------------------------------------- definitions
@dataclass(frozen=True)
class CheckingSystem:
    positions: tuple[str, ...]
    sent: tuple[int, ...]
    groups: tuple[tuple[str, frozenset[str]], ...]       # ordered (name, members)

    @property
    def group_names(self) -> tuple[str, ...]:
        return tuple(name for name, _ in self.groups)

    def value(self, position: str) -> int:
        return self.sent[self.positions.index(position)]


@dataclass(frozen=True)
class AddedGroup:
    name: str
    members: frozenset[str]          # existing positions only (the extra position is held separately)
    extra_position: str
    extra_value: int                 # the extra position's sent value, chosen so the group passes as sent


def build_system(positions: Sequence[str], sent_sequence: str, groups: Mapping[str, Sequence[str]]) -> CheckingSystem:
    """Validate and freeze a checking system. Every group must pass on the sent sequence."""
    labels = tuple(positions)
    if not labels or any(not isinstance(p, str) or not p for p in labels) or len(set(labels)) != len(labels):
        raise C4OracleError("positions must be distinct non-empty labels")
    if not isinstance(sent_sequence, str) or len(sent_sequence) != len(labels) or set(sent_sequence) - {"0", "1"}:
        raise C4OracleError("sent sequence must be a 0/1 string with one value per position")
    if not isinstance(groups, Mapping) or not groups:
        raise C4OracleError("at least one group is required")
    frozen = []
    for name, members in groups.items():
        member_list = list(members)
        if not isinstance(name, str) or not name or not member_list or len(set(member_list)) != len(member_list):
            raise C4OracleError(f"group {name!r} must have a name and distinct members")
        if set(member_list) - set(labels):
            raise C4OracleError(f"group {name!r} contains unknown positions")
        frozen.append((name, frozenset(member_list)))
    system = CheckingSystem(labels, tuple(int(b) for b in sent_sequence), tuple(frozen))
    if not all(bitwise_group_results(system, ()).values()):
        raise C4OracleError("every group must pass on the sent sequence")
    return system


def build_added_group(system: CheckingSystem, name: str, members_with_extra: Sequence[str],
                      extra_position: str = "P8") -> AddedGroup:
    """Validate an added group such as (an invented example) G4 = {P2, P5, P8}; compute the extra position's sent value."""
    members = list(members_with_extra)
    if not isinstance(name, str) or not name or name in system.group_names:
        raise C4OracleError("added group needs a new name")
    if len(set(members)) != len(members) or members.count(extra_position) != 1:
        raise C4OracleError("added group must contain the extra position exactly once and no duplicates")
    if extra_position in system.positions:
        raise C4OracleError("the extra position must not be an existing position")
    existing = frozenset(m for m in members if m != extra_position)
    if not existing or existing - set(system.positions):
        raise C4OracleError("added group must contain at least one existing position and no unknown positions")
    extra_value = sum(system.value(p) for p in existing) % 2
    return AddedGroup(name, existing, extra_position, extra_value)


# --------------------------------------------------------------------------- flip sets
def normalize_flips(system: CheckingSystem, flips: Iterable[str]) -> frozenset[str]:
    """Return the flip set; raise on non-string, unknown or duplicated labels. Empty is allowed."""
    items = list(flips)
    if any(not isinstance(p, str) for p in items):
        raise C4OracleError("position labels must be strings")
    unknown = sorted(set(items) - set(system.positions))
    if unknown:
        raise C4OracleError(f"unknown positions: {', '.join(unknown)}")
    if len(set(items)) != len(items):
        raise C4OracleError("duplicate positions")
    return frozenset(items)


def ordered(system: CheckingSystem, flips: Iterable[str]) -> tuple[str, ...]:
    """Flip set in position order (for stable display and comparison)."""
    chosen = set(flips)
    return tuple(p for p in system.positions if p in chosen)


# --------------------------------------------------------------------------- original groups
def group_flip_counts(system: CheckingSystem, flips: Iterable[str]) -> dict[str, int]:
    """Number of flipped positions inside each group, in group order."""
    chosen = normalize_flips(system, flips)
    return {name: len(members & chosen) for name, members in system.groups}


def group_results(system: CheckingSystem, flips: Iterable[str]) -> dict[str, bool]:
    """True = the group passes on the received sequence (even count of flipped members)."""
    return {name: count % 2 == 0 for name, count in group_flip_counts(system, flips).items()}


def received_bits(system: CheckingSystem, flips: Iterable[str]) -> tuple[int, ...]:
    chosen = normalize_flips(system, flips)
    return tuple(bit ^ (position in chosen) for position, bit in zip(system.positions, system.sent))


def bitwise_group_results(system: CheckingSystem, flips: Iterable[str]) -> dict[str, bool]:
    """Independent recomputation from the received bits: True = even number of 1s in the group."""
    bits = dict(zip(system.positions, received_bits(system, flips)))
    return {name: sum(bits[p] for p in members) % 2 == 0 for name, members in system.groups}


def failing_groups(system: CheckingSystem, flips: Iterable[str]) -> tuple[str, ...]:
    return tuple(name for name, passes in group_results(system, flips).items() if not passes)


def is_detected(system: CheckingSystem, flips: Iterable[str]) -> bool:
    return bool(failing_groups(system, flips))


# --------------------------------------------------------------------------- added group (G4 with P8)
def _added_flips(system: CheckingSystem, added: AddedGroup, flips: Iterable[str]) -> frozenset[str]:
    items = list(flips)
    if added.extra_position in items:
        raise C4OracleError(f"{added.extra_position} never flips")
    return normalize_flips(system, items)


def added_group_flip_count(system: CheckingSystem, added: AddedGroup, flips: Iterable[str]) -> int:
    return len(added.members & _added_flips(system, added, flips))


def added_group_passes(system: CheckingSystem, added: AddedGroup, flips: Iterable[str]) -> bool:
    return added_group_flip_count(system, added, flips) % 2 == 0


def bitwise_added_group_passes(system: CheckingSystem, added: AddedGroup, flips: Iterable[str]) -> bool:
    """Independent recomputation including the extra position's value (which never flips)."""
    bits = dict(zip(system.positions, received_bits(system, _added_flips(system, added, flips))))
    return (sum(bits[p] for p in added.members) + added.extra_value) % 2 == 0


@dataclass(frozen=True)
class CorruptionEvaluation:
    flips: tuple[str, ...]
    counts: dict[str, int]
    failing: tuple[str, ...]
    detected: bool                                 # by the original groups
    added_count: Optional[int] = None
    added_passes: Optional[bool] = None
    detected_with_added: Optional[bool] = None     # by the original groups or the added group


def evaluate_corruption(system: CheckingSystem, flips: Iterable[str],
                        added: Optional[AddedGroup] = None) -> CorruptionEvaluation:
    """Full evaluation of one flip set (e.g. the fixed corruption F) against G1-G3 and optionally G4."""
    chosen = _added_flips(system, added, flips) if added else normalize_flips(system, flips)
    counts = group_flip_counts(system, chosen)
    failing = tuple(name for name, count in counts.items() if count % 2)
    if added is None:
        return CorruptionEvaluation(ordered(system, chosen), counts, failing, bool(failing))
    added_count = added_group_flip_count(system, added, chosen)
    return CorruptionEvaluation(ordered(system, chosen), counts, failing, bool(failing),
                                added_count, added_count % 2 == 0, bool(failing) or added_count % 2 == 1)


# --------------------------------------------------------------------------- stated counts
@dataclass(frozen=True)
class StatedCountComparison:
    true_counts: dict[str, int]
    mismatched: tuple[str, ...]     # groups whose stated count differs from the true count
    unstated: tuple[str, ...]       # groups for which no count was stated


def compare_stated_counts(true_counts: Mapping[str, int],
                          stated: Mapping[str, Optional[int]]) -> StatedCountComparison:
    """Compare counts a learner stated (as extracted later) with the true counts. Pure comparison: deciding what a
    mismatch means (e.g. a single-count slip) is the scoring layer's job."""
    mismatched, unstated = [], []
    for name, count in true_counts.items():
        value = stated.get(name)
        if value is None:
            unstated.append(name)
        elif isinstance(value, bool) or not isinstance(value, int) or value != count:
            mismatched.append(name)
    return StatedCountComparison(dict(true_counts), tuple(mismatched), tuple(unstated))


# --------------------------------------------------------------------------- constructions
@dataclass(frozen=True)
class ConstructionResult:
    valid: bool
    reasons: tuple[str, ...]
    flips: tuple[str, ...]                          # in position order, known positions only
    evaluation: Optional[CorruptionEvaluation]      # None when the flip set is malformed
    added_justification: Justification = "not_supplied"


def _well_formed(system: CheckingSystem, flips: Sequence[str],
                 extra_position: Optional[str]) -> tuple[list[str], frozenset[str]]:
    reasons: list[str] = []
    items = list(flips)
    if any(not isinstance(p, str) for p in items):
        reasons.append(INVALID_POSITION)
        items = [p for p in items if isinstance(p, str)]
    if extra_position is not None and extra_position in items:
        reasons.append(CONTAINS_EXTRA_POSITION)
    if set(items) - set(system.positions) - ({extra_position} if extra_position else set()):
        reasons.append(INVALID_POSITION)
    if len(set(items)) != len(items):
        reasons.append(DUPLICATE_POSITION)
    known = frozenset(p for p in items if p in system.positions)
    if not items:
        reasons.append(EMPTY)
    return list(dict.fromkeys(reasons)), known


def validate_part3(system: CheckingSystem, flips: Sequence[str], part1_flips: Iterable[str]) -> ConstructionResult:
    """Part 3: odd number of flips, passes every original group, differs from the Part 1 corruption."""
    reasons, known = _well_formed(system, flips, None)
    if reasons:
        return ConstructionResult(False, tuple(reasons), ordered(system, known), None)
    evaluation = evaluate_corruption(system, known)
    if len(known) % 2 == 0:
        reasons.append(EVEN_SIZE)
    if evaluation.detected:
        reasons.append(DETECTED_BY_ORIGINAL_GROUPS)
    if known == normalize_flips(system, part1_flips):
        reasons.append(SAME_AS_PART1)
    return ConstructionResult(not reasons, tuple(reasons), evaluation.flips, evaluation)


def validate_part4b(system: CheckingSystem, added: AddedGroup, flips: Sequence[str],
                    part3_constructions: Iterable[Iterable[str]],
                    stated_added_count: Optional[int] = None) -> ConstructionResult:
    """Part 4(b): passes G1-G3 and the added group, contains no extra position, differs from EVERY Part 3 corruption.

    ``part3_constructions`` are the learner's Part 3 flip sets as written (valid or not); entries that are not
    well-formed are compared on their known positions. ``stated_added_count`` is the learner's stated number of
    flipped positions inside the added group, when extracted; ``added_justification`` reports whether it agrees with
    the true count. It never changes ``valid``: whether the justification is present and adequate is decided later.
    """
    reasons, known = _well_formed(system, flips, added.extra_position)
    if reasons:
        return ConstructionResult(False, tuple(reasons), ordered(system, known), None)
    evaluation = evaluate_corruption(system, known, added)
    if evaluation.detected:
        reasons.append(DETECTED_BY_ORIGINAL_GROUPS)
    if not evaluation.added_passes:
        reasons.append(DETECTED_BY_ADDED_GROUP)
    previous = [frozenset(p for p in c if isinstance(p, str) and p in system.positions) for c in part3_constructions]
    if known in previous:
        reasons.append(SAME_AS_PART3)
    justification: Justification = "not_supplied"
    if stated_added_count is not None:
        justification = ("consistent" if not isinstance(stated_added_count, bool)
                         and stated_added_count == evaluation.added_count else "inconsistent")
    return ConstructionResult(not reasons, tuple(reasons), evaluation.flips, evaluation, justification)


# --------------------------------------------------------------------------- enumeration
def all_corruptions(system: CheckingSystem) -> tuple[tuple[str, ...], ...]:
    """Every non-empty flip set over the system's positions, by size then position order."""
    if len(system.positions) > MAX_ENUMERATION_POSITIONS:
        raise C4OracleError("too many positions to enumerate")
    return tuple(c for n in range(1, len(system.positions) + 1) for c in combinations(system.positions, n))


def undetected_corruptions(system: CheckingSystem) -> tuple[tuple[str, ...], ...]:
    return tuple(c for c in all_corruptions(system) if not is_detected(system, c))


def still_undetected_corruptions(system: CheckingSystem, added: AddedGroup) -> tuple[tuple[str, ...], ...]:
    return tuple(c for c in undetected_corruptions(system) if added_group_passes(system, added, c))
