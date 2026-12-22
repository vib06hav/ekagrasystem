"""C4 V2 contract-driven assessment bank: section-specific validation (REVIEW CANDIDATE, not human-approved).

Pure and offline. Every mathematical statement in a C4 bank - MCQ keys, the systems, Part 1, corruption F, G4/P8 and the
accepted Part 3 / Part 4(b) constructions - is recomputed here with ``c4_oracle``; a bank whose stored data disagrees
with the recomputation is rejected. Used by ``count_driven_assessment`` (C4 only, in addition to its generic checks)
and by the offline bank builder. It never repairs a bank and holds no answer content of its own.
"""
from __future__ import annotations

import re
from typing import Any, Mapping

from solo_harness.runtime import c4_contract_judge as judge
from solo_harness.runtime import c4_oracle as oracle

SECTION = "C4"
SOLO_FROM, SOLO_TO, SOLO_TARGET = "Relational", "Extended Abstract", "R_to_EA"
POSITIONS = tuple(f"P{i}" for i in range(1, 8))
GROUPS = ("G1", "G2", "G3")
SETS = ("A", "B", "C")
MCQ_IDS = ("MCQ1", "MCQ2", "MCQ3")
OPTION_IDS = ("A", "B", "C", "D")
ARRANGEMENT_KEYS = frozenset({"label", "positions", "sent_sequence", "groups"})
SYSTEM1, SYSTEM2 = "System 1", "System 2"
# Candidate role / subsection mapping (Stage 0 proposal). Subsection IDs are the locked curriculum subsections; the
# objective-level references in a bank are LOCAL mapping proposals and are not validated as official identifiers.
ROLES = {"MCQ1": ("group_membership_overlap_effect", ["C4.1"]),
         "MCQ2": ("general_non_detection_condition_application", ["C4.2"]),
         "MCQ3": ("added_rule_evaluation_against_specified_pattern", ["C4.3"]),
         "SUB1": ("generalization_counterexample_and_added_rule_evaluation", ["C4.1", "C4.2", "C4.3"])}
COVERAGE_GAPS = ("C4.1.O01", "C4.1.O05", "C4.3.O06")
SUB_PARTS = ("Part 1.", "Part 2.", "Part 3.", "Part 4.", "(a)", "(b)")
_LABEL_TOKEN = re.compile(r"\b([PG])(\d+)\b")


# --------------------------------------------------------------------------- small parsers of the approved wording
def _plist(text: str) -> list[str]:
    return re.findall(r"\bP\d+\b", text)


def q1_claim(text: str):
    """Failing-group set an approved Q1 option claims, or None if the wording is not recognised."""
    t = text.strip()
    if re.match(r"G1, G2 and G3 all fail\b", t):
        return frozenset(GROUPS)
    m = re.match(r"Only (G[1-3]) fails\b", t)
    if m:
        return frozenset({m.group(1)})
    m = re.match(r"(G[1-3]) and (G[1-3]) fail; (G[1-3]) passes\b", t)
    if m and len({m.group(1), m.group(2), m.group(3)}) == 3:
        return frozenset({m.group(1), m.group(2)})
    if re.match(r"No group fails\b", t):
        return frozenset()
    return None


def q2_claim(text: str):
    m = re.fullmatch(r"Case 1 is (detected|undetected); Case 2 is (detected|undetected); Case 3 is (detected|undetected)\.",
                     text.strip())
    return tuple(x == "detected" for x in m.groups()) if m else None


_Q3 = {"Neither corruption would now be detected.": (False, False), "Both corruptions would now be detected.": (True, True),
       "Only Corruption 1 would now be detected.": (True, False), "Only Corruption 2 would now be detected.": (False, True)}


def q3_claim(text: str):
    return _Q3.get(text.strip())


# --------------------------------------------------------------------------- systems
def system_problems(arrangement: Any, label: str) -> list[str]:
    if not isinstance(arrangement, Mapping) or set(arrangement) != ARRANGEMENT_KEYS:
        return [f"arrangement must have exactly {sorted(ARRANGEMENT_KEYS)}"]
    problems = []
    if arrangement.get("label") != label:
        problems.append(f"arrangement label must be {label!r}")
    if list(arrangement.get("positions") or ()) != list(POSITIONS):
        problems.append("arrangement positions must be exactly P1-P7 in order")
    groups = arrangement.get("groups")
    if not isinstance(groups, Mapping) or list(groups) != list(GROUPS):
        problems.append("arrangement groups must be exactly G1, G2, G3 in order")
    if problems:
        return problems
    try:
        oracle.build_system(arrangement["positions"], arrangement["sent_sequence"], arrangement["groups"])
    except (oracle.C4OracleError, TypeError) as exc:
        problems.append(f"invalid system: {exc}")
    return problems


def _system(arrangement: Mapping) -> oracle.CheckingSystem:
    return oracle.build_system(arrangement["positions"], arrangement["sent_sequence"], arrangement["groups"])


def _labels_ok(text: str, allow_p8: bool) -> list[str]:
    bad = []
    for kind, number in _LABEL_TOKEN.findall(text):
        n = int(number)
        if kind == "P" and not (1 <= n <= 7 or (allow_p8 and n == 8)):
            bad.append(f"P{n}")
        if kind == "G" and not (1 <= n <= (4 if allow_p8 else 3)):
            bad.append(f"G{n}")
    return sorted(set(bad))


# --------------------------------------------------------------------------- MCQ recomputation
def mcq_oracle(qid: str, stem: str, options: list[str], system: oracle.CheckingSystem) -> dict:
    """Recompute an MCQ's facts from its public stem and the displayed System 1. Raises C4OracleError on bad wording."""
    claims: dict[str, Any] = {}
    if qid == "MCQ1":
        m = re.match(r"(P\d) and (P\d) flip; no other position flips\.", stem)
        if not m:
            raise oracle.C4OracleError("MCQ1 stem does not name two flipped positions in the approved wording")
        flips = oracle.ordered(system, oracle.normalize_flips(system, m.groups()))
        failing = oracle.failing_groups(system, flips)
        for letter, text in zip(OPTION_IDS, options):
            claim = q1_claim(text)
            if claim is None:
                raise oracle.C4OracleError(f"MCQ1 option {letter} wording is not recognised")
            claims[letter] = {"claims_failing": sorted(claim), "true": claim == frozenset(failing)}
        facts = {"flips": list(flips), "group_counts": dict(oracle.group_flip_counts(system, flips)),
                 "failing_groups": list(failing)}
    elif qid == "MCQ2":
        cases = [_plist(line) for line in re.findall(r"^Case \d: (.*)$", stem, re.M)]
        if len(cases) != 3 or not all(cases):
            raise oracle.C4OracleError("MCQ2 stem must list three cases")
        evals = [oracle.evaluate_corruption(system, oracle.normalize_flips(system, c)) for c in cases]
        truth = tuple(e.detected for e in evals)
        for letter, text in zip(OPTION_IDS, options):
            claim = q2_claim(text)
            if claim is None:
                raise oracle.C4OracleError(f"MCQ2 option {letter} wording is not recognised")
            claims[letter] = {"claims_detected": list(claim), "true": claim == truth}
        facts = {"cases": [list(e.flips) for e in evals], "detected": list(truth),
                 "group_counts": [dict(e.counts) for e in evals],
                 "odd_size_undetected_case_present": any(len(e.flips) % 2 and not e.detected for e in evals)}
    elif qid == "MCQ3":
        corr = [_plist(x) for x in re.findall(r"Corruption \d flips (.*?)\.", stem)]
        g4 = re.search(r"G4 = \{([^}]*)\}", stem)
        if len(corr) != 2 or not g4 or "P8 never flips" not in stem or "G4 passes before transmission" not in stem:
            raise oracle.C4OracleError("MCQ3 stem must state two corruptions, G4 with P8, and that P8 never flips")
        added = oracle.build_added_group(system, "G4", _plist(g4.group(1)), "P8")
        evals = [oracle.evaluate_corruption(system, oracle.normalize_flips(system, c), added) for c in corr]
        if any(e.detected for e in evals):
            raise oracle.C4OracleError("MCQ3 corruptions must pass G1-G3, as the stem states")
        truth = tuple(not e.added_passes for e in evals)
        for letter, text in zip(OPTION_IDS, options):
            claim = q3_claim(text)
            if claim is None:
                raise oracle.C4OracleError(f"MCQ3 option {letter} wording is not recognised")
            claims[letter] = {"claims_detected_by_g4": list(claim), "true": claim == truth}
        facts = {"corruptions": [list(e.flips) for e in evals], "added_group": {"name": "G4", "members": sorted(
                     added.members, key=lambda p: int(p[1:])) + ["P8"], "extra_position": "P8",
                     "extra_value": added.extra_value},
                 "g4_counts": [e.added_count for e in evals], "detected_by_g4": list(truth)}
    else:
        raise oracle.C4OracleError(f"unknown MCQ {qid}")
    true_options = [k for k, v in claims.items() if v["true"]]
    return {"system": SYSTEM1, "facts": facts, "option_checks": claims, "true_options": true_options}


# --------------------------------------------------------------------------- subjective recomputation
def _fmt(flips) -> list[str]:
    return [p for p in POSITIONS if p in set(flips)]


def subjective_reference(case: Mapping) -> dict:
    """Every private oracle fact about SUB1, recomputed from the frozen case. Raises C4OracleError if the case is bad."""
    c4 = judge.build_case(case)
    system, added = c4.system, c4.added
    p1 = oracle.evaluate_corruption(system, c4.part1_flips, added)
    f = oracle.evaluate_corruption(system, c4.f_flips, added)
    undetected = oracle.undetected_corruptions(system)
    odd = [c for c in undetected if len(c) % 2]
    still = oracle.still_undetected_corruptions(system, added)
    return {
        "part1": {"flips": _fmt(c4.part1_flips), "group_counts": dict(p1.counts), "failing_groups": list(p1.failing),
                  "g4_overlap": p1.added_count},
        "fixed_corruption_f": {"flips": _fmt(c4.f_flips), "group_counts": dict(f.counts), "detected_by_g1_g3": f.detected,
                               "g4_count": f.added_count, "detected_by_g4": not f.added_passes},
        "g4": {"members": _fmt(added.members) + ["P8"], "extra_position": "P8", "extra_value": added.extra_value,
               "passes_as_sent": True, "p8_never_flips": True},
        "accepted_part3_constructions": [_fmt(c) for c in odd],
        "accepted_part4b_constructions": [_fmt(c) for c in still],
        "counts": {"undetected": len(undetected), "odd_size_undetected": len(odd), "still_undetected_with_g4": len(still),
                   "odd_size_detected_by_g4": sum(1 for c in odd if c not in still),
                   "smallest_undetected_size": min(len(c) for c in undetected)},
    }


def _construction_reference_problems(case: Mapping, ref: Mapping) -> list[str]:
    """The stored score-2 reference constructions must be accepted by the oracle and distinct from each other."""
    c4 = judge.build_case(case)
    p3, p4 = ref.get("part3"), ref.get("part4b")
    problems = []
    r3 = oracle.validate_part3(c4.system, p3 or [], c4.part1_flips)
    if not r3.valid:
        problems.append(f"score-2 reference Part 3 construction is invalid: {list(r3.reasons)}")
    r4 = oracle.validate_part4b(c4.system, c4.added, p4 or [], [p3 or []])
    if not r4.valid:
        problems.append(f"score-2 reference Part 4(b) construction is invalid: {list(r4.reasons)}")
    return problems


# --------------------------------------------------------------------------- set and bank validation
def validate_set(set_id: str, data: Mapping) -> list[tuple[str | None, str]]:
    """C4-specific problems of one set as (question id, reason). Generic structure is checked by count_driven."""
    out: list[tuple[str | None, str]] = []

    def add(qid, reason):
        out.append((qid, reason))

    try:
        public, private = data["public"], data["private"]
        pub_mcq, prv_mcq = public["mcqs"], private["mcqs"]
        pub_sub, prv_sub = public["subjectives"][0], private["subjectives_resolved"][0]
    except (KeyError, IndexError, TypeError):
        return [(None, "C4 set must have public/private mcqs and one subjective")]
    if not isinstance(public.get("notation"), str) or "Tables show the sequence as sent" not in public["notation"]:
        add(None, "C4 notation guide is missing")
    system1 = None
    for pub, prv in zip(pub_mcq, prv_mcq):
        qid = pub.get("id")
        role, subs = ROLES.get(qid, (None, None))
        if (prv.get("role"), prv.get("subsection_refs")) != (role, subs):
            add(qid, f"role/subsection_refs must be {role} / {subs}")
        problems = system_problems(pub.get("arrangement"), SYSTEM1)
        for p in problems:
            add(qid, p)
        if problems:
            continue
        if system1 is None:
            system1 = pub["arrangement"]
        elif pub["arrangement"] != system1:
            add(qid, "every MCQ of a set must show the same System 1")
        bad = _labels_ok(pub.get("stem", "") + " ".join(o.get("text", "") for o in pub.get("options", [])), qid == "MCQ3")
        if bad:
            add(qid, f"invalid position or group labels {bad}")
        try:
            recomputed = mcq_oracle(qid, pub["stem"], [o["text"] for o in pub["options"]], _system(pub["arrangement"]))
        except (oracle.C4OracleError, KeyError, TypeError) as exc:
            add(qid, f"MCQ cannot be recomputed: {exc}")
            continue
        if recomputed["true_options"] != [prv.get("correct_option_id")]:
            add(qid, f"oracle finds true options {recomputed['true_options']}, key is {prv.get('correct_option_id')!r}")
        if prv.get("oracle") != recomputed:
            add(qid, "stored MCQ oracle differs from the recomputation")
        if qid == "MCQ2" and recomputed["facts"]["odd_size_undetected_case_present"]:
            add(qid, "MCQ2 must not contain an odd-size undetected case (reserved for SUB1 Part 3)")
    # ---- subjective
    qid = pub_sub.get("id")
    contract, case = prv_sub.get("contract") or {}, prv_sub.get("case") or {}
    problems = system_problems(pub_sub.get("arrangement"), SYSTEM2)
    for p in problems:
        add(qid, p)
    if problems:
        return out
    prompt = pub_sub.get("prompt", "")
    if any(part not in prompt for part in SUB_PARTS) or not prompt.startswith("Use System 2."):
        add(qid, "prompt must use System 2 and label Part 1, 2, 3 and 4 (a)/(b)")
    bad = _labels_ok(prompt, True)
    if bad:
        add(qid, f"invalid position or group labels {bad}")
    sys_case = case.get("system") if isinstance(case, Mapping) else None
    if not isinstance(sys_case, Mapping) or dict(sys_case) != dict(pub_sub["arrangement"]):
        add(qid, "case.system must equal the displayed System 2 arrangement")
    m1 = re.search(r"Part 1\. (P\d) and (P\d) flip;", prompt)
    mg4 = re.search(r"G4 = \{([^}]*)\}", prompt)
    mf = re.search(r"Corruption F flips (.*?) and passes G1–G3", prompt)
    if not (m1 and mg4 and mf):
        add(qid, "prompt must state the Part 1 flips, G4 and corruption F in the approved wording")
    else:
        if sorted(m1.groups()) != sorted(case.get("part1_flips") or []):
            add(qid, "prompt Part 1 flips differ from case.part1_flips")
        if sorted(_plist(mg4.group(1))) != sorted((case.get("added_group") or {}).get("members") or []):
            add(qid, "prompt G4 differs from case.added_group")
        if sorted(_plist(mf.group(1))) != sorted(case.get("fixed_corruption_f") or []):
            add(qid, "prompt corruption F differs from case.fixed_corruption_f")
    for problem in judge.check_item(contract, case):
        add(qid, problem)
    role, subs = ROLES["SUB1"]
    expect = {"id": f"C4-SET-{set_id}-SUB1", "type": "SUBJECTIVE", "transition_id": SECTION, "assessment_mode": judge.MODE,
              "solo_target": SOLO_TARGET, "shared_role": role, "mapped_locked_subsections": subs,
              "validator_version": judge.VALIDATOR_VERSION}
    for key, value in expect.items():
        if contract.get(key) != value:
            add(qid, f"contract.{key} must be {value!r}")
    if not isinstance(contract.get("contradiction_rule"), str) or not contract["contradiction_rule"].strip():
        add(qid, "contract.contradiction_rule is missing")
    ref = prv_sub.get("offline_oracle_reference")
    try:
        recomputed = subjective_reference(case)
    except (oracle.C4OracleError, TypeError, AttributeError) as exc:
        add(qid, f"case cannot be recomputed: {exc}")
        return out
    if not isinstance(ref, Mapping):
        add(qid, "offline_oracle_reference is missing")
        return out
    for key, value in recomputed.items():
        if ref.get(key) != value:
            add(qid, f"offline_oracle_reference.{key} differs from the oracle recomputation")
    if len(recomputed["part1"]["failing_groups"]) != 1:
        add(qid, "Part 1 must fail exactly one group")
    if not set(recomputed["part1"]["flips"]) <= set(recomputed["fixed_corruption_f"]["flips"]):
        add(qid, "the Part 1 pair must lie inside corruption F")
    if recomputed["part1"]["g4_overlap"] != 1 or recomputed["fixed_corruption_f"]["g4_count"] != 1:
        add(qid, "Part 1 and F must each overlap G4 in exactly one position")
    if any("P8" in c for c in recomputed["accepted_part3_constructions"] + recomputed["accepted_part4b_constructions"]):
        add(qid, "accepted constructions must never contain P8")
    try:
        for problem in _construction_reference_problems(case, ref.get("score_2_reference") or {}):
            add(qid, problem)
    except (oracle.C4OracleError, TypeError) as exc:
        add(qid, f"score-2 reference cannot be checked: {exc}")
    return out


def validate_bank_level(bank: Mapping) -> list[tuple[str | None, str | None, str]]:
    """C4 bank-level and cross-set problems as (set id, question id, reason)."""
    out: list[tuple[str | None, str | None, str]] = []
    if bank.get("solo_target") != SOLO_TARGET:
        out.append((None, None, f"solo_target must be {SOLO_TARGET}"))
    slots = (bank.get("blueprint") or {}).get("slots") or []
    for slot in slots:
        role, subs = ROLES.get(slot.get("slot"), (None, None))
        if (slot.get("role"), slot.get("subsections")) != (role, subs):
            out.append((None, slot.get("slot"), f"blueprint role/subsections must be {role} / {subs}"))
    gaps = (bank.get("blueprint") or {}).get("coverage_gaps") or []
    if sorted(g.get("id") for g in gaps if isinstance(g, Mapping)) != sorted(COVERAGE_GAPS):
        out.append((None, None, f"blueprint.coverage_gaps must record {list(COVERAGE_GAPS)}"))
    sets = bank.get("sets") or {}
    shapes = {}
    for set_id in SETS:
        try:
            case = sets[set_id]["private"]["subjectives_resolved"][0]["case"]
            ref = subjective_reference(case)
        except Exception:                                       # reported by validate_set
            continue
        shapes[set_id] = (tuple(sorted(ref["counts"].items())), len(ref["part1"]["failing_groups"]), ref["part1"]["g4_overlap"],
                          len(ref["fixed_corruption_f"]["flips"]), ref["fixed_corruption_f"]["g4_count"])
    if len(set(shapes.values())) > 1:
        out.append((None, "SUB1", f"sets are not structurally parallel: {shapes}"))
    return out


def validate_bank(bank: Mapping) -> list[str]:
    """Every C4-specific problem in a whole bank (strings). The generic count-driven checks are separate."""
    problems = [f"[{s or '-'}/{q or '-'}] {r}" for s, q, r in validate_bank_level(bank)]
    for set_id in SETS:
        data = (bank.get("sets") or {}).get(set_id)
        if not isinstance(data, Mapping):
            problems.append(f"[{set_id}/-] set is missing")
            continue
        problems += [f"[{set_id}/{q or '-'}] {r}" for q, r in validate_set(set_id, data)]
    return problems
