"""Backward-compatible normalization of frozen assessment snapshots (Phase 3.1).

Standalone and side-effect free: no database, web, LLM or file access. Nothing
in this module touches stored data, and it never writes anything back to a
stored snapshot (inputs are deep-copied into immutable structures). It is imported
by ``count_driven_assessment`` (and through it by the runtime and web layers) to
validate and read frozen ``v051.fixed.2`` snapshots.

Supported ``schema_version`` values
-----------------------------------
Legacy (single subjective question, written by existing code):
  ``v051.fixed.1``  fixed-bank freeze (``fixed_assessment.construct_fixed_assessment``)
  ``v051.native.1`` dynamic v0.5.1 generation (``v051_assessment``)
  ``v04.native.2``  dynamic v0.4 generation (``v04_assessment``)
New list-based format:
  ``v051.fixed.2``  any number of MCQ and SUBJECTIVE questions
``None`` (NULL column): accepted only if the snapshot *exactly* matches exactly one
legacy structure; the result is flagged ``legacy_unversioned=True``.
Anything else fails closed (``UnknownSchemaVersionError``).

``v051.fixed.2`` layout (no section-specific counts are imposed)::

    public  = {"questions": [
                 {"id": "Q1", "order": 1, "type": "MCQ", "stem": "...",
                  "options": [{"id": "A", "text": "..."}, ...],
                  "grid": [...optional...], "arrangement": {...optional...}},
                 {"id": "Q7", "order": 7, "type": "SUBJECTIVE", "prompt": "...",
                  "arrangement": {...optional...}}],
               "notation": "...optional..."}
    private = {"questions": [
                 {"id": "Q1", "order": 1, "type": "MCQ", "correct_option_id": "A",
                  "solo": {...optional...}, ...},
                 {"id": "Q7", "order": 7, "type": "SUBJECTIVE",
                  "resolved": {"contract": {"score_anchor": {"0": "..", "1": "..", "2": ".."}},
                               "case": {...}},
                  "solo": {...optional...}}],
               ...optional private extras}

Public and private entries are matched by id and must agree on type and order.
``order`` values are exactly 1..N (sequential, no gaps), matching how legacy
snapshots are numbered and how the template numbers questions (``loop.index``).
Validation errors carry only a code and a structural path - never snapshot values.

Public allowlist for ``v051.fixed.2`` (every other key is rejected at every level).
The visual fields are the rendering contracts the existing template consumes
(``templates/partials/session_main.html``: ``question.grid``, ``assessment_arrangement``,
``view.f1_public_assessment.notation``) and that the real C2-C4 banks contain:
  top level   ``questions``, ``notation`` (non-empty text)
  MCQ         ``id order type stem options grid arrangement``; option = ``{id, text}``
  SUBJECTIVE  ``id order type prompt arrangement``
  grid        non-empty list of non-empty text rows
  arrangement ``{label, positions[text], sent_sequence(text, one char per position),
              groups{name: [text]}}``
The recursive private-key denylist is applied first, as a second security layer.

Score anchors (exactly one complete key set, every value non-empty text; stored keys are
preserved verbatim - nothing is rewritten and no converting accessor exists):
  ``v051.fixed.1`` / ``v051.fixed.2``  numeric only: ``"0","1","2"`` (the fixed-bank JSON form)
  ``v051.native.1``  numeric ``"0","1","2"`` OR word ``"zero","one","two"``, never mixed.
      The dynamic path stores the raw YAML blueprint item as the contract
      (``v051_assessment.py:76,89``; ``ai.py:566-569``) and all 16 v0.5 YAML SUBJECTIVE items
      use word keys; the numeric form is only read by the ``fixed_*`` assessment-mode branch
      (``v051_assessment.py:99-107``). Both are accepted because no stored row was inspected.
  ``v04.native.2``  word only: ``"zero","one","two"``. The v0.4 slot is the blueprint item
      from ``08_SCIENTIFIC_YAML/assessment_families.yaml`` (``v04_native._slot``), and all 16
      SUBJECTIVE items of the v0.4 (and v0.5) YAML carry that form. Verified against repository
      source, not against stored database rows; the v0.4 loader does not enforce the field.

SOLO metadata (``v051.fixed.2`` private question entries only): an optional ``solo``
mapping. No existing assessment contract defines a per-question SOLO field set (the only
related contract field is the subjective contract's ``solo_target`` text), so no fields are
required and no taxonomy is invented. If a subjective contract has ``solo_target`` it must
be non-empty text.

Unsupported on normalized objects: ``copy.deepcopy``, ``pickle``, ``dataclasses.asdict``
and ``hash`` (they hold read-only mappings). Use ``NormalizedSnapshot.thaw()`` for an
independent mutable copy.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any, Mapping

# Real assessment content nests about 5 levels. 100 is far above that but far below
# Python's recursion limit, so excessive nesting yields a controlled error.
MAX_NESTING_DEPTH = 100

FIXED_1 = "v051.fixed.1"
NATIVE_1 = "v051.native.1"
V04_NATIVE_2 = "v04.native.2"
FIXED_2 = "v051.fixed.2"
LEGACY_VERSIONS = (FIXED_1, NATIVE_1, V04_NATIVE_2)
SUPPORTED_VERSIONS = (*LEGACY_VERSIONS, FIXED_2)

MCQ = "MCQ"
SUBJECTIVE = "SUBJECTIVE"

# Structural keys that must never appear (at any depth, as a dict key) in public data.
PRIVATE_KEYS = frozenset({
    "correct_option_id", "correct_answer", "oracle", "contract", "case", "score_anchor",
    "subsection_refs", "option_feedback", "verified_case", "slot_id", "instance_id", "slot",
    "subjective_resolved", "resolved", "assessment_call_audit", "writer_call_id",
    "reviewer_call_id", "rubric", "solo", "audit",
})


class SnapshotValidationError(ValueError):
    """Malformed snapshot. ``code`` and ``path`` are safe to log (no snapshot values)."""

    def __init__(self, code: str, path: str = ""):
        self.code, self.path = code, path
        super().__init__(f"{code}: {path}" if path else code)


class UnknownSchemaVersionError(SnapshotValidationError):
    pass


# --------------------------------------------------------------------------- immutability
def _freeze(value: Any, path: str = "$", _stack: tuple = ()) -> Any:
    if isinstance(value, (Mapping, list, tuple)):
        if len(_stack) >= MAX_NESTING_DEPTH:
            raise SnapshotValidationError("excessive_nesting", path)
        if any(value is seen for seen in _stack):
            raise SnapshotValidationError("cyclic_structure", path)
        stack = _stack + (value,)
        if isinstance(value, Mapping):
            out = {}
            for key, item in value.items():
                if not isinstance(key, str):
                    raise SnapshotValidationError("non_string_key", path)
                out[key] = _freeze(item, f"{path}.{key}", stack)
            return MappingProxyType(out)
        return tuple(_freeze(item, f"{path}[{i}]", stack) for i, item in enumerate(value))
    if isinstance(value, float) and not math.isfinite(value):
        raise SnapshotValidationError("non_finite_number", path)
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    raise SnapshotValidationError("unsupported_value_type", path)


def thaw(value: Any) -> Any:
    """Return a mutable deep copy (plain dict/list) of a frozen structure."""
    if isinstance(value, Mapping):
        return {key: thaw(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [thaw(item) for item in value]
    return value


def _leaks(value: Any, path: str = "$") -> str | None:
    """Path of the first private structural key found in public data, else None."""
    if isinstance(value, Mapping):
        for key, item in value.items():
            if str(key).lower() in PRIVATE_KEYS:
                return f"{path}.{key}"
            found = _leaks(item, f"{path}.{key}")
            if found:
                return found
    elif isinstance(value, (list, tuple)):
        for i, item in enumerate(value):
            found = _leaks(item, f"{path}[{i}]")
            if found:
                return found
    return None


# --------------------------------------------------------------------------- canonical form
@dataclass(frozen=True)
class NormalizedQuestion:
    id: str
    order: int
    type: str                                   # "MCQ" | "SUBJECTIVE"
    public: Mapping[str, Any]                   # exactly what a participant may see
    private: Mapping[str, Any] = field(repr=False)  # key / rubric; never project publicly
    solo: Mapping[str, Any] | None = field(default=None, repr=False)

    def thaw(self) -> dict[str, Any]:
        """Independent mutable copy of this question, including private data."""
        return {"id": self.id, "order": self.order, "type": self.type, "public": thaw(self.public),
                "private": thaw(self.private), "solo": thaw(self.solo) if self.solo is not None else None}

    @property
    def answer_key(self) -> str | None:
        return self.private.get("correct_option_id") if self.type == MCQ else None

    @property
    def rubric(self) -> Mapping[str, Any] | None:
        """Subjective grading material (contract, or v0.4 slot)."""
        if self.type != SUBJECTIVE:
            return None
        return self.private.get("contract") or self.private.get("slot")

    @property
    def option_ids(self) -> tuple[str, ...]:
        return tuple(o["id"] for o in self.public.get("options", ())) if self.type == MCQ else ()


@dataclass(frozen=True)
class NormalizedSnapshot:
    format: str                                 # effective format (one of SUPPORTED_VERSIONS)
    schema_version: str | None                  # as stored (None = NULL column)
    legacy: bool
    legacy_unversioned: bool
    questions: tuple[NormalizedQuestion, ...]
    public_extras: Mapping[str, Any] = field(default_factory=lambda: MappingProxyType({}))
    private_extras: Mapping[str, Any] = field(default_factory=lambda: MappingProxyType({}), repr=False)
    bank_version: str | None = None
    metadata: Mapping[str, Any] = field(default_factory=lambda: MappingProxyType({}), repr=False)

    @property
    def mcqs(self) -> tuple[NormalizedQuestion, ...]:
        return tuple(q for q in self.questions if q.type == MCQ)

    @property
    def subjectives(self) -> tuple[NormalizedQuestion, ...]:
        return tuple(q for q in self.questions if q.type == SUBJECTIVE)

    def question(self, question_id: str) -> NormalizedQuestion:
        for q in self.questions:
            if q.id == question_id:
                return q
        raise KeyError(question_id)

    def thaw(self) -> dict[str, Any]:
        """Complete independent mutable representation of the normalized data.

        Includes PRIVATE data (answer keys, rubrics, audit, metadata) - never send the
        result to a participant; use ``public_projection()`` for that. Every nested
        dict/list is a fresh copy, so mutating it cannot affect this object.
        ``copy.deepcopy``, ``pickle``, ``dataclasses.asdict`` and ``hash`` are not supported.
        """
        return {"format": self.format, "schema_version": self.schema_version, "legacy": self.legacy,
                "legacy_unversioned": self.legacy_unversioned, "bank_version": self.bank_version,
                "questions": [q.thaw() for q in self.questions],
                "public_extras": thaw(self.public_extras), "private_extras": thaw(self.private_extras),
                "metadata": thaw(self.metadata)}

    def public_projection(self) -> dict[str, Any]:
        """Participant-safe plain dict. Legacy formats reproduce the stored public
        snapshot exactly (what ``assessment_persistence.public_projection`` returns)."""
        out: dict[str, Any] = {}
        if self.legacy:
            out["mcqs"] = [thaw(q.public) for q in self.mcqs]
            out["subjective"] = thaw(self.subjectives[0].public)
        else:
            out["questions"] = [thaw(q.public) for q in self.questions]
        out.update(thaw(self.public_extras))
        return out


# --------------------------------------------------------------------------- primitives
def _text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _need(cond: bool, code: str, path: str) -> None:
    if not cond:
        raise SnapshotValidationError(code, path)


def _dict(value: Any, path: str, code: str = "not_an_object") -> Mapping:
    _need(isinstance(value, Mapping), code, path)
    return value


def _check_options(options: Any, path: str) -> tuple[str, ...]:
    _need(isinstance(options, (list, tuple)) and len(options) >= 2, "malformed_options", path)
    ids = []
    for i, opt in enumerate(options):
        p = f"{path}[{i}]"
        _need(isinstance(opt, Mapping) and _text(opt.get("id")) and _text(opt.get("text")), "malformed_options", p)
        ids.append(opt["id"])
    _need(len(set(ids)) == len(ids), "duplicate_option_id", path)
    return tuple(ids)


def _check_public_mcq(q: Mapping, path: str) -> None:
    _need(_text(q.get("id")), "missing_question_id", path)
    _need(_text(q.get("stem")), "missing_stem", path)
    _check_options(q.get("options"), path + ".options")


def _check_public_subjective(q: Mapping, path: str) -> None:
    _need(_text(q.get("id")), "missing_question_id", path)
    _need(_text(q.get("prompt")), "missing_prompt", path)


ANCHOR_LEVELS = frozenset({"0", "1", "2"})                  # canonical (banks, fixed.1/.2)
V04_ANCHOR_LEVELS = frozenset({"zero", "one", "two"})       # YAML blueprint items (v0.4, v0.5)
# Accepted key sets per format. Exactly ONE complete set must match; stored keys are never rewritten.
# v051.native.1 stores the raw YAML blueprint item (word keys); numeric keys are accepted too
# because its fixed-mode reader (v051_assessment.py:99-107) uses them.
_NUMERIC_ONLY = (ANCHOR_LEVELS,)
_WORD_ONLY = (V04_ANCHOR_LEVELS,)
_NUMERIC_OR_WORD = (ANCHOR_LEVELS, V04_ANCHOR_LEVELS)


def _check_anchor(anchor: Any, allowed: tuple, path: str) -> None:
    _need(isinstance(anchor, Mapping) and bool(anchor), "missing_score_anchor", path)
    _need(any(set(anchor) == levels for levels in allowed), "invalid_score_anchor_levels", path)
    _need(all(_text(v) for v in anchor.values()), "missing_score_anchor", path)


def _check_resolved(resolved: Any, path: str, *, rubric_key: str, solo_target: bool = False,
                    anchor_levels: tuple = _NUMERIC_ONLY) -> None:
    resolved = _dict(resolved, path, "missing_subjective_rubric")
    case = resolved.get("case")
    _need(isinstance(case, Mapping), "missing_subjective_case", path + ".case")
    rubric = resolved.get(rubric_key)
    _need(isinstance(rubric, Mapping) and bool(rubric), "missing_subjective_rubric", f"{path}.{rubric_key}")
    if rubric_key == "contract":
        _check_anchor(rubric.get("score_anchor"), anchor_levels, f"{path}.contract.score_anchor")
    else:  # v0.4 slot: the Judge requires slot["type"] == "SUBJECTIVE"
        _need(rubric.get("type") == SUBJECTIVE, "missing_subjective_rubric", f"{path}.slot")
        _check_anchor(rubric.get("score_anchor"), _WORD_ONLY, f"{path}.slot.score_anchor")
    if solo_target and "solo_target" in rubric:
        _need(_text(rubric["solo_target"]), "malformed_solo_metadata", f"{path}.{rubric_key}.solo_target")


def _check_mcq_key(private_q: Mapping, option_ids: tuple[str, ...], path: str) -> None:
    key = private_q.get("correct_option_id")
    _need(_text(key) and key in option_ids, "missing_answer_key", path)


def _check_solo(value: Any, path: str) -> Mapping | None:
    """Optional per-question SOLO metadata: outer type only (see module docstring)."""
    if value is None:
        return None
    return _dict(value, path, "malformed_solo_metadata")


# --------------------------------------------------------------------------- legacy
@dataclass(frozen=True)
class _LegacySpec:
    public_top_optional: frozenset
    public_top_required: frozenset
    private_top: frozenset
    mcq_private: frozenset
    rubric_key: str          # "contract" or "slot"
    mcq_public_optional: frozenset = frozenset()
    anchor_levels: tuple = _NUMERIC_ONLY      # accepted score_anchor key sets (exactly one must match)


_SPECS = {
    FIXED_1: _LegacySpec(frozenset({"notation"}), frozenset({"mcqs", "subjective"}),
                         frozenset({"mcqs", "subjective_resolved"}),
                         frozenset({"id", "correct_option_id", "role", "subsection_refs", "oracle"}),
                         "contract", frozenset({"grid", "arrangement"})),
    NATIVE_1: _LegacySpec(frozenset(), frozenset({"mcqs", "subjective"}),
                          frozenset({"mcqs", "subjective_resolved"}),
                          frozenset({"id", "correct_option_id", "contract", "verified_case"}),
                          "contract", anchor_levels=_NUMERIC_OR_WORD),
    V04_NATIVE_2: _LegacySpec(frozenset(), frozenset({"instructions", "mcqs", "subjective"}),
                              frozenset({"mcqs", "subjective_resolved", "assessment_call_audit"}),
                              frozenset({"id", "correct_option_id", "slot_id", "instance_id", "oracle"}),
                              "slot"),
}
_MCQ_PUBLIC_BASE = frozenset({"id", "stem", "options"})
_SUBJECTIVE_PUBLIC_OPTIONAL = frozenset({"arrangement"})


def _normalize_legacy(fmt: str, public: Mapping, private: Mapping, strict: bool):
    spec = _SPECS[fmt]
    pkeys, vkeys = set(public), set(private)
    _need(spec.public_top_required <= pkeys, "missing_public_field", "$.public")
    _need(spec.private_top <= vkeys, "missing_private_field", "$.private")
    if strict:  # unversioned: whole structure must match exactly
        _need(pkeys <= spec.public_top_required | spec.public_top_optional, "structure_mismatch", "$.public")
        _need(vkeys == spec.private_top, "structure_mismatch", "$.private")
    pub_mcqs, priv_mcqs = public["mcqs"], private["mcqs"]
    _need(isinstance(pub_mcqs, (list, tuple)) and len(pub_mcqs) > 0, "malformed_mcqs", "$.public.mcqs")
    _need(isinstance(priv_mcqs, (list, tuple)) and len(priv_mcqs) > 0, "malformed_mcqs", "$.private.mcqs")
    if fmt == V04_NATIVE_2:
        _need(_text(public["instructions"]), "missing_public_field", "$.public.instructions")
        audit = private["assessment_call_audit"]
        _need(isinstance(audit, (list, tuple)) and all(isinstance(a, Mapping) for a in audit),
              "malformed_audit", "$.private.assessment_call_audit")
    sub_pub = _dict(public["subjective"], "$.public.subjective")
    _check_public_subjective(sub_pub, "$.public.subjective")
    if strict:
        _need(sub_pub["id"] == "SUB1" and set(sub_pub) <= {"id", "prompt"} | _SUBJECTIVE_PUBLIC_OPTIONAL,
              "structure_mismatch", "$.public.subjective")

    pub_by_id: dict[str, Mapping] = {}
    for i, q in enumerate(pub_mcqs):
        p = f"$.public.mcqs[{i}]"
        _check_public_mcq(_dict(q, p), p)
        if strict:
            _need(_MCQ_PUBLIC_BASE <= set(q) <= _MCQ_PUBLIC_BASE | spec.mcq_public_optional, "structure_mismatch", p)
        _need(q["id"] not in pub_by_id and q["id"] != sub_pub["id"], "duplicate_question_id", p)
        pub_by_id[q["id"]] = q
    priv_by_id: dict[str, Mapping] = {}
    for i, q in enumerate(priv_mcqs):
        p = f"$.private.mcqs[{i}]"
        _dict(q, p)
        _need(_text(q.get("id")), "missing_question_id", p)
        _need(q["id"] not in priv_by_id, "duplicate_question_id", p)
        _need(spec.mcq_private <= set(q), "missing_answer_key" if "correct_option_id" not in q else "missing_private_field", p)
        if strict:
            _need(set(q) == spec.mcq_private, "structure_mismatch", p)
        priv_by_id[q["id"]] = q
    _need(set(pub_by_id) == set(priv_by_id), "question_id_mismatch", "$.mcqs")
    resolved = private["subjective_resolved"]
    _check_resolved(resolved, "$.private.subjective_resolved", rubric_key=spec.rubric_key,
                    anchor_levels=spec.anchor_levels)

    questions = []
    for order, q in enumerate(pub_mcqs, start=1):
        pq = priv_by_id.get(q["id"])
        _need(pq is not None, "question_id_mismatch", "$.mcqs")
        ids = tuple(o["id"] for o in q["options"])
        _check_mcq_key(pq, ids, f"$.private.mcqs[{order - 1}]")
        questions.append(NormalizedQuestion(q["id"], order, MCQ, _freeze(q), _freeze(pq)))
    questions.append(NormalizedQuestion(sub_pub["id"], len(pub_mcqs) + 1, SUBJECTIVE,
                                        _freeze(sub_pub), _freeze(resolved)))
    public_extras = {k: public[k] for k in public if k not in ("mcqs", "subjective")}
    private_extras = {k: private[k] for k in private if k not in ("mcqs", "subjective_resolved")}
    return tuple(questions), public_extras, private_extras


# --------------------------------------------------------------------------- v051.fixed.2
FIXED2_PUBLIC_TOP = frozenset({"questions", "notation"})
FIXED2_PUBLIC_MCQ = frozenset({"id", "order", "type", "stem", "options", "grid", "arrangement"})
FIXED2_PUBLIC_SUBJECTIVE = frozenset({"id", "order", "type", "prompt", "arrangement"})
FIXED2_OPTION = frozenset({"id", "text"})
ARRANGEMENT_KEYS = frozenset({"label", "positions", "sent_sequence", "groups"})


def _text_list(value: Any, path: str, code: str) -> None:
    _need(isinstance(value, (list, tuple)) and len(value) > 0 and all(_text(v) for v in value), code, path)


def _check_arrangement(a: Any, path: str) -> None:
    """Rendering contract of ``assessment_arrangement`` in session_main.html."""
    a = _dict(a, path, "malformed_arrangement")
    _need(set(a) == ARRANGEMENT_KEYS, "malformed_arrangement", path)
    _need(_text(a["label"]), "malformed_arrangement", path + ".label")
    _text_list(a["positions"], path + ".positions", "malformed_arrangement")
    _need(_text(a["sent_sequence"]) and len(a["sent_sequence"]) == len(a["positions"]),
          "malformed_arrangement", path + ".sent_sequence")   # template indexes it per position
    groups = a["groups"]
    _need(isinstance(groups, Mapping) and len(groups) > 0, "malformed_arrangement", path + ".groups")
    for name, members in groups.items():
        _text_list(members, f"{path}.groups.{name}", "malformed_arrangement")


def _check_fixed2_public_question(q: Mapping, path: str) -> None:
    """Strict allowlist: every undeclared key, at any level, is rejected."""
    allowed = FIXED2_PUBLIC_MCQ if q["type"] == MCQ else FIXED2_PUBLIC_SUBJECTIVE
    for key in q:
        _need(key in allowed, "undeclared_public_field", f"{path}.{key}")
    if q["type"] == MCQ:
        for i, option in enumerate(q["options"]):
            for key in option:
                _need(key in FIXED2_OPTION, "undeclared_public_field", f"{path}.options[{i}].{key}")
        texts = [o["text"].strip() for o in q["options"]]
        _need(len(set(texts)) == len(texts), "duplicate_option_text", path + ".options")
        if "grid" in q:
            _text_list(q["grid"], path + ".grid", "malformed_grid")
    if "arrangement" in q:
        _check_arrangement(q["arrangement"], path + ".arrangement")


def _normalize_fixed2(public: Mapping, private: Mapping):
    found = _leaks(public, "$.public")          # second layer first: a leak is the more serious code
    _need(found is None, "private_field_in_public", found or "")
    for key in public:
        _need(key in FIXED2_PUBLIC_TOP, "undeclared_public_field", f"$.public.{key}")
    if "notation" in public:
        _need(_text(public["notation"]), "malformed_notation", "$.public.notation")
    _need("questions" in public, "missing_public_field", "$.public.questions")
    _need("questions" in private, "missing_private_field", "$.private.questions")
    pub_q, priv_q = public["questions"], private["questions"]
    _need(isinstance(pub_q, (list, tuple)) and pub_q, "malformed_questions", "$.public.questions")
    _need(isinstance(priv_q, (list, tuple)) and priv_q, "malformed_questions", "$.private.questions")

    def index(items, side):
        out: dict[str, Mapping] = {}
        orders: set[int] = set()
        for i, q in enumerate(items):
            p = f"$.{side}.questions[{i}]"
            _dict(q, p)
            _need(_text(q.get("id")), "missing_question_id", p)
            _need(q["id"] not in out, "duplicate_question_id", p)
            _need(q.get("type") in (MCQ, SUBJECTIVE), "invalid_question_type", p)
            o = q.get("order")
            _need(isinstance(o, int) and not isinstance(o, bool) and o >= 1, "invalid_order", p)
            _need(o not in orders, "duplicate_order", p)
            orders.add(o)
            out[q["id"]] = q
        return out

    pub_by_id, priv_by_id = index(pub_q, "public"), index(priv_q, "private")
    _need(set(pub_by_id) == set(priv_by_id), "question_id_mismatch", "$.questions")
    questions = []
    for qid, pq in pub_by_id.items():
        vq = priv_by_id[qid]
        p = f"$.questions[{qid}]"
        _need(pq["type"] == vq["type"], "question_type_mismatch", p)
        _need(pq["order"] == vq["order"], "question_order_mismatch", p)
        solo = _check_solo(vq.get("solo"), p + ".solo")
        if pq["type"] == MCQ:
            _check_public_mcq(pq, p)
            _check_fixed2_public_question(pq, p)
            _check_mcq_key(vq, tuple(o["id"] for o in pq["options"]), p)
            private_part = vq
        else:
            _check_public_subjective(pq, p)
            _check_fixed2_public_question(pq, p)
            _check_resolved(vq.get("resolved"), p + ".resolved", rubric_key="contract", solo_target=True)
            private_part = vq["resolved"]
        questions.append(NormalizedQuestion(qid, pq["order"], pq["type"], _freeze(pq), _freeze(private_part),
                                            _freeze(solo) if solo is not None else None))
    questions.sort(key=lambda q: q.order)
    _need([q.order for q in questions] == list(range(1, len(questions) + 1)),
          "non_contiguous_order", "$.questions")       # order is exactly 1..N
    public_extras = {k: v for k, v in public.items() if k != "questions"}
    private_extras = {k: v for k, v in private.items() if k != "questions"}
    return tuple(questions), public_extras, private_extras


# --------------------------------------------------------------------------- entry point
def normalize_snapshot(public_snapshot: Any, private_snapshot: Any, schema_version: str | None,
                       metadata: Mapping | None = None) -> NormalizedSnapshot:
    """Normalize a stored public/private snapshot pair into a canonical question list.

    Pure and deterministic; never mutates its inputs. Raises ``SnapshotValidationError``
    (``UnknownSchemaVersionError`` for unrecognised versions). ``metadata`` is the optional
    ``frozen_metadata_snapshot``; a string ``bank_version`` in it is surfaced.
    """
    try:
        return _normalize_snapshot(public_snapshot, private_snapshot, schema_version, metadata)
    except RecursionError:  # safety net; _freeze normally reports excessive_nesting first
        raise SnapshotValidationError("excessive_nesting", "$") from None


def _normalize_snapshot(public_snapshot, private_snapshot, schema_version, metadata):
    if schema_version is not None and not isinstance(schema_version, str):
        raise UnknownSchemaVersionError("unknown_schema_version", "$.schema_version")
    if schema_version is not None and schema_version not in SUPPORTED_VERSIONS:
        raise UnknownSchemaVersionError("unknown_schema_version", "$.schema_version")
    _need(public_snapshot is not None, "missing_public_snapshot", "$.public")
    _need(private_snapshot is not None, "missing_private_snapshot", "$.private")
    public = _dict(public_snapshot, "$.public", "malformed_public_snapshot")
    private = _dict(private_snapshot, "$.private", "malformed_private_snapshot")
    _need(bool(public), "missing_public_snapshot", "$.public")
    _need(bool(private), "missing_private_snapshot", "$.private")
    if metadata is not None:
        _dict(metadata, "$.metadata", "malformed_metadata")
        _freeze(metadata, "$.metadata")
    # type / key / finite-number / cycle / depth validation of every input up front
    _freeze(public, "$.public"), _freeze(private, "$.private")

    unversioned = schema_version is None
    if unversioned:
        matches = []
        for fmt in LEGACY_VERSIONS:
            try:
                matches.append((fmt, _normalize_legacy(fmt, public, private, strict=True)))
            except SnapshotValidationError:
                continue
        if not matches:
            raise SnapshotValidationError("unversioned_snapshot_not_recognized", "$")
        if len(matches) > 1:
            raise SnapshotValidationError("unversioned_snapshot_ambiguous", "$")
        fmt, (questions, public_extras, private_extras) = matches[0]
    elif schema_version == FIXED_2:
        fmt = FIXED_2
        questions, public_extras, private_extras = _normalize_fixed2(public, private)
    else:
        fmt = schema_version
        questions, public_extras, private_extras = _normalize_legacy(fmt, public, private, strict=False)

    # Public side must carry no private structural key, at any depth.
    for i, q in enumerate(questions):
        found = _leaks(q.public, f"$.public.questions[{i}]")
        _need(found is None, "private_field_in_public", found or "")
    found = _leaks(public_extras, "$.public")
    _need(found is None, "private_field_in_public", found or "")

    bank_version = (metadata or {}).get("bank_version")
    return NormalizedSnapshot(
        format=fmt, schema_version=schema_version, legacy=fmt in LEGACY_VERSIONS,
        legacy_unversioned=unversioned, questions=questions,
        public_extras=_freeze(public_extras), private_extras=_freeze(private_extras),
        bank_version=bank_version if isinstance(bank_version, str) else None,
        metadata=_freeze(metadata or {}),
    )
