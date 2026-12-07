# C4 Phase 2 — Instructional move review

Design artifact only. Runtime implementation follows the existing C2 scaffold; no new prompt mechanism or additional answer rubric. All completion evidence is preserved from Phase 1. Visual descriptions below are normative plans, not persisted learner-visible context.

## Word-cap comparison

| Section | P1 total | P2 no hints | P2 all hints | P3 total |
|---|---:|---:|---:|---:|
| C1 | 645 | 1135 | 1680 | 700 |
| C2 | 1040 | 1670 | 2740 | 1110 |
| C3 | 835 | 1195 | 1895 | 870 |
| C4 | 1270 | 1850 | 2755 | 1240 |

Ceilings exclude repairs, doubts, visual text and learner responses.

## Decisions

- Use exact C2 scaffold in Phase 3; this review envelope is not the runtime overlay.
- Question premises are scoped facts using the existing C2 first-guided-turn selector; Tutor goal is still sent as in C2. No experimental question prompt, additional answer rubric or fixed hints.
- Preserve all Phase 1 completion evidence and scientific case selections. C4.2 P2 M03 presents two cases, then teaches third in FINAL.
- Omit redundant C4.1 M05 panels for all pedagogies; C4.2 P2 M05 question is text-only to support recall/counterexample reasoning, then complete contrast displayed.
- Keep full scientific position names; no internal case identifiers on learner-facing visuals. Phase 4 must author actual descriptions from rendered information, not treat visual plans as already displayed.
- C4.3 added group conclusions require initially valid rule and unchanged new checking bit; distinguish Group A/B from Candidate A/B.
- C4.1 P2 M01 and M05 use concise recalled premises; no cross-move transcript context.
- Caps are ceilings, not measured teaching length; live performance remains untested.

## C4.1 — Generalizing Parity Checking Beyond Rows and Columns

### P1

#### C4.1-P1-M01

**Teaching goal:** Recall single parity as one complete group and full 2D parity as overlapping complete rows and columns. Define a checking group as an agreed set of transmitted positions including its checking information, satisfying an agreed even or odd parity rule. Geometry is optional; sender and receiver agree membership and rule. This is still parity checking; effectiveness is a separate question.

**Content references:** C4.1.O01, C4.1.O02, C4.1.O05

**Completion evidence:** Single parity and full 2D parity linked to agreed sets of transmitted positions; complete groups include participating checking bits; even or odd parity convention agreed; group selection need not follow geometry; defining groups does not establish detection effectiveness; no detection claim.

**Selected facts:** structure

**Cap:** 75 words.

**Prompt visual:** None.

**Completed visual:** Compact comparison: familiar valid single-parity frame 101101, full 2D grid 1010 / 0101 / 1111 with complete rows/columns, and a neutral line of selected transmitted positions with overlapping memberships. Full labels; no detection outcomes or new error examples.

#### C4.1-P1-M02

**Teaching goal:** Introduce D1–D4 as data-position labels with values 1100. Work Group A (D1,D2,D3,P): two data ones, so P=0; 1100 passes. D4 is excluded. Contrast P=1, 1101 with three ones, failing before transmission: incorrect construction, not a transmission error.

**Content references:** C4.1.O02, C4.1.O04

**Completion evidence:** Original data positions, exact Group A membership, reason for P=0, exclusion of D4, complete even-parity verification modeled, and the P=1 case explained as a wrongly built group before transmission rather than a transmission error.

**Selected facts:** data, group_a

**Cap:** 80 words.

**Prompt visual:** None.

**Completed visual:** Data 1100 labelled D1–D4. Group A D1,D2,D3,P. Compare P=0: 1100, 2 ones, PASS with P=1: 1101, 3 ones, FAIL; label second as proposed invalid construction before transmission. D4 outside A.

#### C4.1-P1-M03

**Teaching goal:** Construct Group B from D2,D3,D4,Q: data 100 has one one, so Q=1; 1001 passes. Group A also passes. Transmit 110001 in D1,D2,D3,D4,P,Q order. Explain D2/D3 shared, D1/P only A, D4/Q only B; overlap means counting the same position in both rules.

**Content references:** C4.1.O02, C4.1.O03, C4.1.O04

**Completion evidence:** Q=1 calculated from Group B, both complete groups pass, and D2/D3 overlap and separate check-bit roles made explicit.

**Selected facts:** data, group_a, group_b

**Cap:** 85 words.

**Prompt visual:** None.

**Completed visual:** Frame 110001 labelled D1–D4,P,Q; A: D1,D2,D3,P =1100 PASS; B: D2,D3,D4,Q =1001 PASS. Label shared D2,D3 and exclusive positions, P=0 Q=1.

#### C4.1-P1-M04

**Teaching goal:** Work receiver verification on received 110001 using agreed even parity and both lists. A selects 1100 including P, B selects 1001 including Q; each has two ones and passes. The receiver needs received bits and agreed memberships and rule, not an original copy. Passing checks alone do not prove unchanged transmission.

**Content references:** C4.1.O03, C4.1.O04

**Completion evidence:** Both receiver checks including P/Q, two-even results, and the receiver information boundary explicitly explained.

**Selected facts:** receiver

**Cap:** 75 words.

**Prompt visual:** None.

**Completed visual:** Received 110001 only, with A and B agreed lists and extracted group bits 1100 and 1001, two ones each, PASS. No sent-frame comparison or changed position.

#### C4.1-P1-M05

**Teaching goal:** Generalize across single parity, complete 2D rows/columns and selected A/B groups. The membership arrangement changes; sender and receiver agree lists and parity, sender chooses checking information and receiver checks each complete list. Explain overlap where relevant. Leave detection effectiveness to the next subsection.

**Content references:** C4.1.O01, C4.1.O02, C4.1.O03, C4.1.O04, C4.1.O05

**Completion evidence:** Explicit cross-system generalization of membership, checking information, receiver verification and scope boundary delivered, ending by noting that what the checks can miss has not yet been addressed.

**Selected facts:** structure, group_b, receiver

**Cap:** 65 words.

**Prompt visual:** None.

**Completed visual:** None.

### P2

#### C4.1-P2-M01

**Teaching goal:** Briefly recall familiar group arrangements and ask the stored question before defining the new concept. After the response explain agreement on membership (what to count) and parity rule (what is valid), including transmitted checking information. Define checking group; groups may overlap and need not follow geometry. Separate definition from detection effectiveness.

**Content references:** C4.1.O01, C4.1.O02, C4.1.O05

**Completion evidence:** One genuine open response opportunity about what sender and receiver must agree; the correct explanation (agreed list plus parity rule) given afterwards without mastery gating; checking group defined as an agreed selection of positions; explicit statement that detection effectiveness is a separate question; no detection claim.

**Selected facts:** structure

**Question:** What would the sender and receiver need to settle before sending for such checks to work, and why does each thing matter?

**Initial premises:** Single parity checks a complete frame; full 2D parity checks each complete row and column. Now imagine checks covering different selections of positions along a line, with some positions in more than one selection.

**Caps (question / hint 1 / hint 2 / FINAL):** 45 / 25 / 30 / 70 words.

**Prompt visual:** Familiar whole-frame and row/column diagrams plus a neutral line with two overlapping selections; no definition, agreement checklist or conclusion supplied.

**Completed visual:** Compact comparison: familiar valid single-parity frame 101101, full 2D grid 1010 / 0101 / 1111 with complete rows/columns, and a neutral line of selected transmitted positions with overlapping memberships. Full labels; no detection outcomes or new error examples.

#### C4.1-P2-M02

**Teaching goal:** Ask the stored value-and-reason question with P unknown. After the response explain two ones in selected data 110, P=0, 1100 PASS; D4 is not a member. Proposed P=1 gives three ones in 1101 and fails before transmission, so this is a construction mistake rather than a transmission error.

**Content references:** C4.1.O02, C4.1.O04

**Completion evidence:** One guided value-selection opportunity followed by P=0, even count of Group A, D4-exclusion explanation and the statement that P=1 would be a construction mistake, not a transmission error; no compulsory hint or correctness test.

**Selected facts:** data, group_a

**Question:** The sender must choose P before transmitting. What value would you give P, and what is your reasoning?

**Initial premises:** Even parity. Data positions D1,D2,D3,D4 contain 1,1,0,0. Group A contains D1,D2,D3 and checking bit P; D4 is excluded.

**Caps (question / hint 1 / hint 2 / FINAL):** 45 / 25 / 30 / 65 words.

**Prompt visual:** Data 1100 labelled D1–D4; Group A D1,D2,D3,P; P shown as ?. Even parity; no count, chosen P, or result.

**Completed visual:** Data 1100 labelled D1–D4. Group A D1,D2,D3,P. Compare P=0: 1100, 2 ones, PASS with P=1: 1101, 3 ones, FAIL; label second as proposed invalid construction before transmission. D4 outside A.

#### C4.1-P2-M03

**Teaching goal:** Ask the stored overlap question. After the response identify D2 and D3 as members counted in both checks, D1/P only A, D4/Q only B. Explain Q=1 from one one in 100, complete B=1001 PASS, A also passes, and full transmission 110001. Do not demand the value of Q from the learner.

**Content references:** C4.1.O02, C4.1.O03, C4.1.O04

**Completion evidence:** One overlap question, correct identification D2/D3, calculation Q=1 and accurate comparison of A/B memberships delivered.

**Selected facts:** data, group_a, group_b

**Question:** Look at the two lists side by side. What do you notice about how they relate, and what does that mean for how the bits are used?

**Initial premises:** Even parity. Data D1,D2,D3,D4 = 1100. A lists D1,D2,D3,P with P=0. A second group B lists D2,D3,D4 and its checking bit Q, whose value is not yet shown.

**Caps (question / hint 1 / hint 2 / FINAL):** 45 / 25 / 30 / 75 words.

**Prompt visual:** Two membership lists A and B beside data 1100; P=0, Q=?; no highlighting of shared positions or B result/answer.

**Completed visual:** Frame 110001 labelled D1–D4,P,Q; A: D1,D2,D3,P =1100 PASS; B: D2,D3,D4,Q =1001 PASS. Label shared D2,D3 and exclusive positions, P=0 Q=1.

#### C4.1-P2-M04

**Teaching goal:** Ask the stored receiver-verification question. After the response show B selecting D2,D3,D4,Q as 1001 and A selecting D1,D2,D3,P as 1100; two ones each, PASS. Explain received bits and agreed lists/rule suffice to verify; no pristine original is required or presumed. Do not infer no corruption.

**Content references:** C4.1.O03, C4.1.O04

**Completion evidence:** One receiver-membership question, complete A/B checks and correct receiver evidence limits delivered.

**Selected facts:** receiver

**Question:** How does the receiver decide whether Group B's rule holds, and what does it need, and not need, in order to do that?

**Initial premises:** Receiver gets 110001 in order D1,D2,D3,D4,P,Q. Even parity; A lists D1,D2,D3,P; B lists D2,D3,D4,Q.

**Caps (question / hint 1 / hint 2 / FINAL):** 45 / 25 / 30 / 70 words.

**Prompt visual:** Received 110001 with both agreed lists and even parity. No extracted B bits, ones counts, results or receiver-knowledge answer.

**Completed visual:** Received 110001 only, with A and B agreed lists and extracted group bits 1100 and 1001, two ones each, PASS. No sent-frame comparison or changed position.

#### C4.1-P2-M05

**Teaching goal:** Ask the stored synthesis question referring to single parity, full 2D parity and selected A/B lists. After the response explain shared agreed membership, parity rule, checking information and receiver verification; the arrangement and overlap change. Do not require recall of every example value. Leave what checks can miss to the next subsection.

**Content references:** C4.1.O01, C4.1.O02, C4.1.O03, C4.1.O04, C4.1.O05

**Completion evidence:** One open synthesis opportunity and an accurate general explanation of group membership, overlap, shared rule and verification delivered, ending by noting that what the checks can miss has not yet been addressed.

**Selected facts:** structure, group_b, receiver

**Question:** These three arrangements look very different. What do they share, and what really changes between them?

**Initial premises:** Recall single parity, full two-dimensional parity and the selected A/B lists. Refer to these three arrangements by name.

**Caps (question / hint 1 / hint 2 / FINAL):** 35 / 25 / 30 / 65 words.

**Prompt visual:** None.

**Completed visual:** None.

### P3

#### C4.1-P3-M01

**Teaching goal:** Contrast one whole-frame group, complete row/column groups and selected non-grid groups. Hold the agreed parity principle fixed; membership geometry and overlap differ. Define complete checking group including checking information; agree list and convention before checking. This is not a new algorithm, and group definition alone says nothing about effectiveness.

**Content references:** C4.1.O01, C4.1.O02, C4.1.O05

**Completion evidence:** Single parity, 2D parity and agreed selections compared with explicit what-changes and what-stays-the-same; clear checking-group definition; explicit statement that detection effectiveness of a choice of groups is a separate question; no detection claim.

**Selected facts:** structure

**Cap:** 75 words.

**Prompt visual:** None.

**Completed visual:** Compact comparison: familiar valid single-parity frame 101101, full 2D grid 1010 / 0101 / 1111 with complete rows/columns, and a neutral line of selected transmitted positions with overlapping memberships. Full labels; no detection outcomes or new error examples.

#### C4.1-P3-M02

**Teaching goal:** Contrast proposed P=0 and P=1 for Group A with fixed data 1100, members D1,D2,D3,P and even rule. The selected data have two ones; P=0 makes 1100 PASS, P=1 makes 1101 FAIL with three ones. Only checking-bit value changes; D4 is excluded. Invalid construction precedes transmission.

**Content references:** C4.1.O02, C4.1.O04

**Completion evidence:** Both matched constructions, correct counts, fixed members, what stays the same versus what changes, and why one satisfies the agreed rule, with the invalid one labelled a construction mistake rather than a transmission error.

**Selected facts:** data, group_a

**Cap:** 65 words.

**Prompt visual:** None.

**Completed visual:** Data 1100 labelled D1–D4. Group A D1,D2,D3,P. Compare P=0: 1100, 2 ones, PASS with P=1: 1101, 3 ones, FAIL; label second as proposed invalid construction before transmission. D4 outside A.

#### C4.1-P3-M03

**Teaching goal:** Contrast A and B on the same data and even rule, each with its own checking bit. A data 110 has two ones so P=0, B data 100 has one so Q=1; 1100 and 1001 both pass. Different memberships cause different checking values; D2/D3 shared, D1/P only A, D4/Q only B.

**Content references:** C4.1.O02, C4.1.O03, C4.1.O04

**Completion evidence:** Membership, P/Q values, shared D2/D3 positions and common even-parity rule contrasted accurately, including why the two checking-bit values differ (each is set from its own list).

**Selected facts:** data, group_a, group_b

**Cap:** 80 words.

**Prompt visual:** None.

**Completed visual:** Frame 110001 labelled D1–D4,P,Q; A: D1,D2,D3,P =1100 PASS; B: D2,D3,D4,Q =1001 PASS. Label shared D2,D3 and exclusive positions, P=0 Q=1.

#### C4.1-P3-M04

**Teaching goal:** Contrast sender choosing P=0 and Q=1 to satisfy each group with receiver testing received 110001 by selecting A=1100 and B=1001. Same agreed lists and even rule; different task, construction versus verification. Both checks pass. Receiver has no original copy or known history and does not reconstruct it merely by checking.

**Content references:** C4.1.O03, C4.1.O04

**Completion evidence:** Sender and receiver tasks contrasted under the same lists and rule, including separate checking bits and absence of an original-message oracle.

**Selected facts:** group_a, group_b, receiver

**Cap:** 70 words.

**Prompt visual:** None.

**Completed visual:** Received 110001 only, with A and B agreed lists and extracted group bits 1100 and 1001, two ones each, PASS. No sent-frame comparison or changed position.

#### C4.1-P3-M05

**Teaching goal:** Compare all three arrangements: sender and receiver agree lists, choose/check complete bits under the same parity principle. Single parity selects whole frame; 2D selects complete rows and columns; A/B selects named positions. Overlap differs (none between groups in single parity, row/column overlap in 2D, D2/D3 shared in A/B). Detection effectiveness comes next.

**Content references:** C4.1.O01, C4.1.O02, C4.1.O03, C4.1.O04, C4.1.O05

**Completion evidence:** Explicit invariant-versus-variable comparison across all three checking arrangements on the four questions, ending by noting that what the checks can miss has not yet been addressed.

**Selected facts:** structure, group_b, receiver

**Cap:** 75 words.

**Prompt visual:** None.

**Completed visual:** None.

## C4.2 — Developing General Principles of Error Detection

### P1

#### C4.2-P1-M01

**Teaching goal:** Recall valid 110001, both groups passing. Define a flip as a bit changing value during transmission, not invalid sender construction. Identify D1 and checking bit P as members of A only; D2 belongs to both. The instructor knows constructed changes; the receiver has received bits and agreed lists/rule. Do not give changed-frame results.

**Content references:** C4.2.O01, C4.2.O02

**Completion evidence:** Valid frame and both passing groups recalled; a flip defined as a change in transit and distinguished from a construction mistake; membership of D1 (A only), D2 (A and B) and P (A only) stated; the instructor-versus-receiver information boundary stated; no check outcome for any changed frame given yet.

**Selected facts:** base, receiver

**Cap:** 65 words.

**Prompt visual:** None.

**Completed visual:** Valid 110001 with D1–D4,P,Q labels and two membership lists A and B. Both groups pass; no changed frame or changed-frame outcome.

#### C4.2-P1-M02

**Teaching goal:** Work the three separate single flips from valid 110001. Give received frame and each complete group reading/result for D1 (A FAIL/B PASS), D2 (both FAIL), P (A FAIL/B PASS). Explain that one flip reverses parity in every containing group, including a checking bit. Distinguish instructor history from receiver evidence.

**Content references:** C4.2.O01, C4.2.O02, C4.2.O03

**Completion evidence:** Received frames 010001, 100001 and 110011 with each group's reading and result (A FAIL/B PASS; A FAIL/B FAIL; A FAIL/B PASS), the one-flip-reverses-parity explanation, checking bits shown not immune, and the receiver having the received bits and agreed rules, not the known flip history.

**Selected facts:** base, receiver, case_A, case_B, case_C

**Cap:** 95 words.

**Prompt visual:** None.

**Completed visual:** Instructor-constructed changes from valid 110001; order D1,D2,D3,D4,P,Q. Group A: D1,D2,D3,P. Group B: D2,D3,D4,Q. D1: 010001; Group A 0100, 1 flips, FAIL; Group B 1001, 0 flips, PASS | D2: 100001; Group A 1000, 1 flips, FAIL; Group B 0001, 1 flips, FAIL | P: 110011; Group A 1101, 1 flips, FAIL; Group B 1001, 0 flips, PASS.

#### C4.2-P1-M03

**Teaching goal:** Work the two-flip cases D1 and D2, D2 and D3, then D1,D2,D4. Give each received frame, per-group flip count, group reading and result. First is detected (A2 passes, B1 fails); second and third missed (two flips in each group). Explicitly note three flips can escape; total alone does not decide.

**Content references:** C4.2.O01, C4.2.O02, C4.2.O03, C4.2.O04

**Completion evidence:** Received frames 000001, 101001 and 000101 with per-group flip counts (A2/B1; A2/B2; A2/B2), each group's reading and PASS/FAIL, detected for D and undetected for E and F, and an explicit statement that the three-flip change F goes undetected.

**Selected facts:** base, receiver, case_D, case_E, case_F

**Cap:** 100 words.

**Prompt visual:** None.

**Completed visual:** Instructor-constructed changes from valid 110001; order D1,D2,D3,D4,P,Q. Group A: D1,D2,D3,P. Group B: D2,D3,D4,Q. D1, D2: 000001; Group A 0000, 2 flips, PASS; Group B 0001, 1 flips, FAIL | D2, D3: 101001; Group A 1010, 2 flips, PASS; Group B 0101, 2 flips, PASS | D1, D2, D4: 000101; Group A 0000, 2 flips, PASS; Group B 0011, 2 flips, PASS.

#### C4.2-P1-M04

**Teaching goal:** Use all six previously worked histories. State each pair of group flip counts and explain odd flips reverse a satisfied parity, even preserve it. Derive detection iff some group has an odd count, non-detection of corruption iff all have even counts, for either initially valid parity convention. Count flipped positions within each group including checking bits, not total flips or received ones.

**Content references:** C4.2.O01, C4.2.O02, C4.2.O03, C4.2.O04, C4.2.O05

**Completion evidence:** Per-group counts for all six cases given; failed groups shown to hold odd counts and passing changed groups even counts; both conditions stated (detected iff some group holds an odd number of flips; undetected iff every group holds an even number); parity-convention scope and count-inside-each-group (not total flips or ones) stated.

**Selected facts:** base, case_A, case_B, case_C, case_D, case_E, case_F, rule

**Cap:** 95 words.

**Prompt visual:** None.

**Completed visual:** Compact count/result table only; valid 110001, original A and B lists unchanged. D1: Group A: 1 flips, FAIL; Group B: 0 flips, PASS | D2: Group A: 1 flips, FAIL; Group B: 1 flips, FAIL | P: Group A: 1 flips, FAIL; Group B: 0 flips, PASS | D1, D2: Group A: 2 flips, PASS; Group B: 1 flips, FAIL | D2, D3: Group A: 2 flips, PASS; Group B: 2 flips, PASS | D1, D2, D4: Group A: 2 flips, PASS; Group B: 2 flips, PASS. No duplicate frames or extracted group readings in this summary.

#### C4.2-P1-M05

**Teaching goal:** Refute four claims with named counterexamples: D1/D2 detected disproves all two-flip errors missed; D2/D3 missed disproves all two-flip errors caught; D1/D2/D4 missed disproves odd-total always caught; D1/D2/D3 detected (A reads 0010) disproves all three-flip errors missed. Detection means a violated rule, undetected corruption means all satisfied despite change; all passing never proves unchanged.

**Content references:** C4.2.O03, C4.2.O04, C4.2.O05, C4.2.O06

**Completion evidence:** All four claims refuted with the named counterexamples (including D1+D2+D3 caught with A reading 0, 0, 1, 0), the detected/undetected definitions stated, and the statement that all-passing shows rules hold, not that the frame is unchanged.

**Selected facts:** case_D, case_E, case_F, case_G, rule

**Cap:** 95 words.

**Prompt visual:** None.

**Completed visual:** Compact table of four claims and their named counterexamples, with group counts/results from Instructor-constructed changes from valid 110001; order D1,D2,D3,D4,P,Q. Group A: D1,D2,D3,P. Group B: D2,D3,D4,Q. D1, D2: 000001; Group A 0000, 2 flips, PASS; Group B 0001, 1 flips, FAIL | D2, D3: 101001; Group A 1010, 2 flips, PASS; Group B 0101, 2 flips, PASS | D1, D2, D4: 000101; Group A 0000, 2 flips, PASS; Group B 0011, 2 flips, PASS | D1, D2, D3: 001001; Group A 0010, 3 flips, FAIL; Group B 0101, 2 flips, PASS.

### P2

#### C4.2-P2-M01

**Teaching goal:** Recall initially valid frame and define bit flip versus construction mistake, then ask the stored membership question. After the response explain the position must belong to a group for its flip to affect that group; D1/P only A, D2 both. Establish instructor-versus-receiver knowledge; no changed-frame outcome yet.

**Content references:** C4.2.O01, C4.2.O02

**Completion evidence:** One genuine open response opportunity about what determines which checks a flip affects; afterwards the correct explanation (which lists contain the position), membership of D1, D2 and P, and the instructor-versus-receiver boundary delivered without a correctness gate; no check outcome for a changed frame given.

**Selected facts:** base, receiver

**Question:** Before we look at any received frame, what do you need to know about a position to predict which parity checks its flip could affect, and why?

**Initial premises:** Valid even-parity 110001, both checks pass. A=(D1,D2,D3,P), B=(D2,D3,D4,Q). A flip is a transmitted bit changing value in transit, not a sender construction mistake.

**Caps (question / hint 1 / hint 2 / FINAL):** 50 / 25 / 30 / 65 words.

**Prompt visual:** Valid 110001 with D1–D4,P,Q labels and two membership lists A and B. Both groups pass; no changed frame or changed-frame outcome.

**Completed visual:** Valid 110001 with D1–D4,P,Q labels and two membership lists A and B. Both groups pass; no changed frame or changed-frame outcome.

#### C4.2-P2-M02

**Teaching goal:** Ask the stored prediction for the D2 flip. After the response show both groups fail with one flip each: A reads 1000, B reads 0001. Compare separate D1 and P flips, giving received frames 010001 and 110011 with only A failing. Checking bits count as members. Receiver knows received frame and agreed rules, not the constructed history.

**Content references:** C4.2.O01, C4.2.O02, C4.2.O03

**Completion evidence:** One genuine open response opportunity; afterwards A FAIL and B FAIL explained by D2 being on both lists with one flip each, with the D1 and P single-flip contrasts and the receiver boundary delivered, with no correctness gate.

**Selected facts:** base, receiver, case_A, case_B, case_C

**Question:** What will each of the two parity checks report for this received frame, and how do you know?

**Initial premises:** Even parity; A=(D1,D2,D3,P), B=(D2,D3,D4,Q). Instructor flips D2 from 1 to 0 in valid 110001, giving 100001.

**Caps (question / hint 1 / hint 2 / FINAL):** 45 / 30 / 35 / 85 words.

**Prompt visual:** Instructor-constructed changes from valid 110001; order D1,D2,D3,D4,P,Q. Group A: D1,D2,D3,P. Group B: D2,D3,D4,Q. D2: 100001. Show only named flips and received frames; no group counts, extracted group readings, results or detection labels.

**Completed visual:** Instructor-constructed changes from valid 110001; order D1,D2,D3,D4,P,Q. Group A: D1,D2,D3,P. Group B: D2,D3,D4,Q. D1: 010001; Group A 0100, 1 flips, FAIL; Group B 1001, 0 flips, PASS | D2: 100001; Group A 1000, 1 flips, FAIL; Group B 0001, 1 flips, FAIL | P: 110011; Group A 1101, 1 flips, FAIL; Group B 1001, 0 flips, PASS.

#### C4.2-P2-M03

**Teaching goal:** Ask the stored question comparing only D1/D2 and D2/D3. After the response explain D1/D2 yields 000001 with A2 PASS/B1 FAIL, detected; D2/D3 yields 101001 with A2/B2 both PASS, missed. Then show D1/D2/D4 yields 000101, two flips in each group, missed despite three total. Placement matters, not total. No second required question.

**Content references:** C4.2.O02, C4.2.O03, C4.2.O04, C4.2.O06

**Completion evidence:** One genuine open response opportunity comparing D and E; afterwards per-group flip counts and results (A2 PASS/B1 FAIL; A2/B2 PASS; A2/B2 PASS) explained, including the undetected three-flip change and that placement of flips, not the total, decides, with no correctness gate.

**Selected facts:** base, receiver, case_D, case_E, case_F

**Question:** Which of these two changes would escape both checks, and why?

**Initial premises:** Both cases start from valid even-parity 110001. A=(D1,D2,D3,P), B=(D2,D3,D4,Q). First change flips D1 and D2, giving 000001; second flips D2 and D3, giving 101001.

**Caps (question / hint 1 / hint 2 / FINAL):** 45 / 30 / 35 / 95 words.

**Prompt visual:** Instructor-constructed changes from valid 110001; order D1,D2,D3,D4,P,Q. Group A: D1,D2,D3,P. Group B: D2,D3,D4,Q. D1, D2: 000001 | D2, D3: 101001. Show only named flips and received frames; no group counts, extracted group readings, results or detection labels.

**Completed visual:** Instructor-constructed changes from valid 110001; order D1,D2,D3,D4,P,Q. Group A: D1,D2,D3,P. Group B: D2,D3,D4,Q. D1, D2: 000001; Group A 0000, 2 flips, PASS; Group B 0001, 1 flips, FAIL | D2, D3: 101001; Group A 1010, 2 flips, PASS; Group B 0101, 2 flips, PASS | D1, D2, D4: 000101; Group A 0000, 2 flips, PASS; Group B 0011, 2 flips, PASS.

#### C4.2-P2-M04

**Teaching goal:** Recall six cases and which were caught/missed; ask the stored pattern question without giving the general rule. After the response give all six per-group count pairs; explain odd flips reverse and even preserve an initially satisfied check. State both general conditions, either parity convention, and checking-bit inclusion. Count flips inside each group, not total flips or received ones.

**Content references:** C4.2.O01, C4.2.O02, C4.2.O03, C4.2.O04, C4.2.O05

**Completion evidence:** One genuine open response opportunity; afterwards the pattern explained with per-group counts for the six cases, both conditions stated (detected iff some group holds an odd number of flips; undetected iff every group holds an even number), with the convention scope and count-inside-each-group clarification, and no correctness gate.

**Selected facts:** base, case_A, case_B, case_C, case_D, case_E, case_F, rule

**Question:** What pattern separates the two changes that slipped past both checks from the four that were caught?

**Initial premises:** Six previous changes: D1 alone, D2 alone, P alone, D1 and D2 were caught; D2 and D3, D1 and D2 and D4 were missed. The supplied comparison gives their per-group counts and results but not the generalized rule.

**Caps (question / hint 1 / hint 2 / FINAL):** 45 / 30 / 35 / 95 words.

**Prompt visual:** Compact count/result table only; valid 110001, original A and B lists unchanged. D1: Group A: 1 flips, FAIL; Group B: 0 flips, PASS | D2: Group A: 1 flips, FAIL; Group B: 1 flips, FAIL | P: Group A: 1 flips, FAIL; Group B: 0 flips, PASS | D1, D2: Group A: 2 flips, PASS; Group B: 1 flips, FAIL | D2, D3: Group A: 2 flips, PASS; Group B: 2 flips, PASS | D1, D2, D4: Group A: 2 flips, PASS; Group B: 2 flips, PASS. No duplicate frames or extracted group readings in this summary. No generalized odd/even condition or conclusion printed.

**Completed visual:** Compact count/result table only; valid 110001, original A and B lists unchanged. D1: Group A: 1 flips, FAIL; Group B: 0 flips, PASS | D2: Group A: 1 flips, FAIL; Group B: 1 flips, FAIL | P: Group A: 1 flips, FAIL; Group B: 0 flips, PASS | D1, D2: Group A: 2 flips, PASS; Group B: 1 flips, FAIL | D2, D3: Group A: 2 flips, PASS; Group B: 2 flips, PASS | D1, D2, D4: Group A: 2 flips, PASS; Group B: 2 flips, PASS. No duplicate frames or extracted group readings in this summary.

#### C4.2-P2-M05

**Teaching goal:** Present the odd-total claim and ask the stored question. After the response use D1/D2/D4 (A2/B2, both PASS) to refute it; contrast D1/D2/D3 (A3 FAIL/B2 PASS), detected. Define detected versus undetected corruption and state that all passing means rules hold, not proof of unchanged transmission. No need to identify an unseen case in the reply.

**Content references:** C4.2.O03, C4.2.O04, C4.2.O05, C4.2.O06

**Completion evidence:** One genuine open response opportunity; afterwards the claim shown unwarranted via D1+D2+D4 (A2/B2 both PASS), D1+D2+D3 shown caught, definitions of detected/undetected and the all-passing caveat delivered, with no correctness gate.

**Selected facts:** case_F, case_G, rule

**Question:** How would you test this claim against the changes we have seen, and what do you conclude?

**Initial premises:** A classmate claims: If an odd number of bits flip, the checks will always catch it. Refer to previously worked examples; do not supply the counterexample before the response.

**Caps (question / hint 1 / hint 2 / FINAL):** 35 / 25 / 30 / 80 words.

**Prompt visual:** None.

**Completed visual:** Instructor-constructed changes from valid 110001; order D1,D2,D3,D4,P,Q. Group A: D1,D2,D3,P. Group B: D2,D3,D4,Q. D1, D2, D4: 000101; Group A 0000, 2 flips, PASS; Group B 0011, 2 flips, PASS | D1, D2, D3: 001001; Group A 0010, 3 flips, FAIL; Group B 0101, 2 flips, PASS.

### P3

#### C4.2-P3-M01

**Teaching goal:** Compare D1, D2 and checking bit P as possible changed positions. Hold valid frame, lists and even rule fixed; membership differs: D1/P only A, D2 both. Checking bits are transmitted members too. Distinguish a flip in transit from construction error; no changed-frame result yet.

**Content references:** C4.2.O01, C4.2.O02

**Completion evidence:** Positions compared by how many lists contain them with an explicit what-changes and what-stays-the-same; checking bits stated to be counted like data bits; changes in transit distinguished from construction mistakes; no check outcome for a changed frame given.

**Selected facts:** base, receiver

**Cap:** 65 words.

**Prompt visual:** None.

**Completed visual:** Valid 110001 with D1–D4,P,Q labels and two membership lists A and B. Both groups pass; no changed frame or changed-frame outcome.

#### C4.2-P3-M02

**Teaching goal:** Contrast D1, D2 and P single flips (010001,100001,110011). Fixed valid frame, rule and one flip; changed position/membership differs. D1 and P each affect only A (A FAIL/B PASS), D2 affects both (both FAIL). One flip reverses each containing check; role as data or checking bit does not determine the outcome.

**Content references:** C4.2.O01, C4.2.O02, C4.2.O03

**Completion evidence:** D1-only versus D2-only (and P-only) contrasted with results (A FAIL/B PASS; A FAIL/B FAIL; A FAIL/B PASS), what stays the same versus what changes stated, and membership identified as the deciding factor rather than data-versus-checking role or flip count.

**Selected facts:** base, case_A, case_B, case_C

**Cap:** 85 words.

**Prompt visual:** None.

**Completed visual:** Instructor-constructed changes from valid 110001; order D1,D2,D3,D4,P,Q. Group A: D1,D2,D3,P. Group B: D2,D3,D4,Q. D1: 010001; Group A 0100, 1 flips, FAIL; Group B 1001, 0 flips, PASS | D2: 100001; Group A 1000, 1 flips, FAIL; Group B 0001, 1 flips, FAIL | P: 110011; Group A 1101, 1 flips, FAIL; Group B 1001, 0 flips, PASS.

#### C4.2-P3-M03

**Teaching goal:** Contrast D1/D2 with D2/D3: same two flips, different counts per group (2,1 versus 2,2), detected versus missed. Contrast D2/D3 with D1/D2/D4: different totals, same counts (2,2), both missed. Hold valid frame, memberships and even rule fixed; explain why per-group counts, not total, determine outcome.

**Content references:** C4.2.O01, C4.2.O02, C4.2.O03, C4.2.O04, C4.2.O06

**Completion evidence:** Three cases contrasted with per-group flip counts and results; D versus E and E versus F contrasts stated explicitly; conclusion that the per-group count, not the total number of flips, decides detection.

**Selected facts:** base, case_D, case_E, case_F

**Cap:** 95 words.

**Prompt visual:** None.

**Completed visual:** Instructor-constructed changes from valid 110001; order D1,D2,D3,D4,P,Q. Group A: D1,D2,D3,P. Group B: D2,D3,D4,Q. D1, D2: 000001; Group A 0000, 2 flips, PASS; Group B 0001, 1 flips, FAIL | D2, D3: 101001; Group A 1010, 2 flips, PASS; Group B 0101, 2 flips, PASS | D1, D2, D4: 000101; Group A 0000, 2 flips, PASS; Group B 0011, 2 flips, PASS.

#### C4.2-P3-M04

**Teaching goal:** Compare the six cases in detected and missed groups, giving all six count pairs. Hold initial validity and agreed rule fixed; what differs is whether any group has an odd flip count, not total flips. Derive odd reverses/even preserves, both detection conditions, applicability to either initially satisfied parity convention and checking-bit inclusion.

**Content references:** C4.2.O03, C4.2.O04, C4.2.O05

**Completion evidence:** Two columns with per-group counts for all six cases, what changes (whether any group's count is odd) versus what does not separate them (the total), and the parity-convention and checking-bit scope stated.

**Selected facts:** base, case_A, case_B, case_C, case_D, case_E, case_F, rule

**Cap:** 95 words.

**Prompt visual:** None.

**Completed visual:** Compact count/result table only; valid 110001, original A and B lists unchanged. D1: Group A: 1 flips, FAIL; Group B: 0 flips, PASS | D2: Group A: 1 flips, FAIL; Group B: 1 flips, FAIL | P: Group A: 1 flips, FAIL; Group B: 0 flips, PASS | D1, D2: Group A: 2 flips, PASS; Group B: 1 flips, FAIL | D2, D3: Group A: 2 flips, PASS; Group B: 2 flips, PASS | D1, D2, D4: Group A: 2 flips, PASS; Group B: 2 flips, PASS. No duplicate frames or extracted group readings in this summary. Sort into detected and undetected histories; not merely by total flips.

#### C4.2-P3-M05

**Teaching goal:** Contrast D1/D2/D4 and D1/D2/D3: both three flips, same arrangement/rule, different membership counts (2,2 passes versus 3,2 with A failing). Reject odd-total guarantee; cite two-flip D1/D2 detected and D2/D3 missed too. State warranted condition of at least one failed rule, and all-passing caveat.

**Content references:** C4.2.O03, C4.2.O04, C4.2.O05, C4.2.O06

**Completion evidence:** Two three-flip cases contrasted (A2/B2 PASS PASS versus A3/B2 FAIL PASS), the invalid claim rejected, what stays the same versus changes stated, two-flip D/E cited, and the all-passing caveat delivered.

**Selected facts:** case_D, case_E, case_F, case_G, rule

**Cap:** 90 words.

**Prompt visual:** None.

**Completed visual:** Instructor-constructed changes from valid 110001; order D1,D2,D3,D4,P,Q. Group A: D1,D2,D3,P. Group B: D2,D3,D4,Q. D1, D2, D4: 000101; Group A 0000, 2 flips, PASS; Group B 0011, 2 flips, PASS | D1, D2, D3: 001001; Group A 0010, 3 flips, FAIL; Group B 0101, 2 flips, PASS. Brief two-flip contrast: Instructor-constructed changes from valid 110001; order D1,D2,D3,D4,P,Q. Group A: D1,D2,D3,P. Group B: D2,D3,D4,Q. D1, D2: 000001; Group A 0000, 2 flips, PASS; Group B 0001, 1 flips, FAIL | D2, D3: 101001; Group A 1010, 2 flips, PASS; Group B 0101, 2 flips, PASS.

## C4.3 — Applying and Evaluating Generalized Checking Principles

### P1

#### C4.3-P1-M01

**Teaching goal:** Recall D2 and D3 flip to 101001; A and B each contain two flips and pass. A useful added group for this pattern must fail. Starting valid with its new checking bit unchanged, including neither or both flipped positions keeps it even; exactly one makes it fail. More groups alone do not guarantee detection, as A and B show.

**Content references:** C4.3.O03, C4.3.O04

**Completion evidence:** D2+D3 gap shown with A and B each holding two flips and passing; the condition that an added group must contain exactly one of D2 and D3 to fail stated and justified by the odd-count principle; explicit statement that adding checks does not automatically help; the existing two groups cited as showing that the number of groups alone does not guarantee detection.

**Selected facts:** base, target, criterion, rule

**Cap:** 75 words.

**Prompt visual:** None.

**Completed visual:** Instructor history 110001 → 101001, D2 and D3 highlighted; Group A and Group B membership and 2 flips each, both PASS. No added-group answer. Compact comparison for new group: neither flipped position (0 flips PASS), both (2 PASS), exactly one (1 FAIL); new checking bit unchanged, extended frame initially valid.

#### C4.3-P1-M02

**Teaching goal:** Work Candidate A as an alternative design: C contains D1,D2,D4,R, data 110 has two ones so R=0; valid 1100010. With D2 and D3 flipped and R unchanged, received 1010010. A and B pass, C has one flipped member (D2), reads 1000 and fails. It detects this pattern at cost of one bit, not every pattern.

**Content references:** C4.3.O04, C4.3.O07

**Completion evidence:** R=0 and 1100010 derived; received 1010010; C containing only D2 (one flip) reading 1000 and FAILING with A and B passing; odd-count link stated; conclusion limited to this change with no universal claim.

**Selected facts:** base, candidate_A_construction, candidate_A_target, rule

**Cap:** 85 words.

**Prompt visual:** None.

**Completed visual:** Candidate A only: new Group C D1,D2,D4,R, R=0. Valid 1100010 → received 1010010, D2 and D3 flipped, R unchanged. Group A and B 2 flips each PASS; C reads 1000, 1 flip, FAIL. One additional bit.

#### C4.3-P1-M03

**Teaching goal:** Work alternative Candidate B, not simultaneous with A. C contains D2,D3,S; data 10 has one one so S=1, valid 1100011. D2/D3 flip, S unchanged, received 1010011. C reads 011, two flipped members, PASS; A/B also pass. Same extra-bit cost, but this extra check misses the target, refuting any-added-group guarantee. Not globally useless.

**Content references:** C4.3.O04, C4.3.O05, C4.3.O03

**Completion evidence:** S=1 and 1100011 derived; received 1010011; C holding both flips reading 011 and PASSING with A and B passing; even-count explanation and the point that for this change the new group adds no detection given; explicit statement that B is not useless for every change; Candidate B stated as the counterexample to the claim that any added group catches the change.

**Selected facts:** base, candidate_B_construction, candidate_B_target, comparison, rule

**Cap:** 90 words.

**Prompt visual:** None.

**Completed visual:** Candidate B only: new Group C D2,D3,S, S=1. Valid 1100011 → received 1010011, D2 and D3 flipped, S unchanged. Group A/B 2 flips each PASS; C reads 011, 2 flips, PASS. One additional bit. Compare Candidate A C one flip FAIL.

#### C4.3-P1-M04

**Teaching goal:** Evaluate both designs at equal one-bit overhead. Candidate A catches D2/D3 and B misses. For D1,D2,Q flipping with added bits unchanged, A receives 0000000 (A/B/C two flips each, all pass), B receives 0000001 (A/B two each, C one, fails). The second pattern reverses effectiveness. Neither is universally better or shown optimal; judge designs against specified patterns.

**Content references:** C4.3.O04, C4.3.O05, C4.3.O06, C4.3.O07

**Completion evidence:** Equal one-bit overhead stated; D2+D3 result for both candidates; D1+D2+Q worked on both with per-group flip counts (A: 2, 2, 2 all PASS; B: A 2, B 2, C 1 FAIL); conclusion that neither design is better for every change, that none is shown optimal, and that design claims need evidence about named changes.

**Selected facts:** comparison, reverse

**Cap:** 90 words.

**Prompt visual:** None.

**Completed visual:** Compact two-design, two-pattern table. For D2/D3: Candidate A A/B/C counts 2,2,1 (PASS,PASS,FAIL), detected; Candidate B 2,2,2 all PASS, missed. For D1,D2,Q: Candidate A received 0000000, 2,2,2 all PASS, missed; Candidate B received 0000001, 2,2,1 PASS,PASS,FAIL, detected. Both add one transmitted bit. Instructor-known histories; added bits unchanged.

#### C4.3-P1-M05

**Teaching goal:** Introduce X1–X4 data, T/U checking bits; valid 100111, even parity, X=(X1,X3,T) reads 101, Y=(X2,X3,X4,U) reads 0011, both pass. Work X1 alone (000111, X one flip FAIL/Y zero PASS) and X1/T (000101, X two PASS/Y zero PASS). Explain same principle transfers without geometry; added group catches second pattern only with exactly one of X1/T and its own new checking bit unchanged.

**Content references:** C4.3.O01, C4.3.O02, C4.3.O03, C4.3.O07

**Completion evidence:** X/Y definition and valid readings (101 and 0011, both PASS); X1-only 000111 with X FAIL and Y PASS; X1 and T 000101 with X holding two flips and both PASS; same principle with new labels; the condition that an added group must contain exactly one of X1 and T. The added-group condition assumes that its own new checking bit is not flipped.

**Selected facts:** transfer_base, transfer_one, transfer_two, transfer_criterion, rule

**Cap:** 100 words.

**Prompt visual:** None.

**Completed visual:** Unfamiliar arrangement X1,X2,X3,X4,T,U, valid 100111; Group X X1,X3,T =101 PASS, Y X2,X3,X4,U=0011 PASS. Instructor-known X1 alone → 000111, X 1 flip FAIL, Y 0 PASS; X1,T → 000101, X 2 flips PASS, Y 0 PASS. Added group must contain exactly one of X1 and T (own new checking bit unchanged).

### P2

#### C4.3-P2-M01

**Teaching goal:** Ask the stored design question for the missed D2/D3 pattern. After the response explain an added initially valid group must fail for this pattern; with its new bit unchanged it must include exactly one of D2/D3. Neither or both gives an even count. Existing A/B both pass, showing extra checks do not automatically help.

**Content references:** C4.3.O03, C4.3.O04

**Completion evidence:** One genuine open response opportunity; afterwards the condition that an added group must fail for the change, i.e. contain exactly one of D2 and D3, justified by the odd-count principle, with the statement that adding checks does not help by itself, delivered with no correctness gate; the existing two groups cited as showing that the number of groups alone does not guarantee detection.

**Selected facts:** base, target, criterion, rule

**Question:** What would the new group have to do when this change happens, and what does that tell you about which positions it should include?

**Initial premises:** Valid even-parity 110001 changes to 101001 when D2 and D3 flip. A and B each hold two flips and pass. Designers plan one new group; its own checking bit will not flip.

**Caps (question / hint 1 / hint 2 / FINAL):** 45 / 30 / 35 / 70 words.

**Prompt visual:** Instructor history 110001 → 101001, D2 and D3 highlighted; Group A and Group B membership and 2 flips each, both PASS. No added-group answer.

**Completed visual:** Instructor history 110001 → 101001, D2 and D3 highlighted; Group A and Group B membership and 2 flips each, both PASS. No added-group answer. Compact comparison for new group: neither flipped position (0 flips PASS), both (2 PASS), exactly one (1 FAIL); new checking bit unchanged, extended frame initially valid.

#### C4.3-P2-M02

**Teaching goal:** Ask the stored prediction about Candidate A Group C. After the response explain selected data 110 gives R=0 and initially valid 1100010; received 1010010. C includes D2 not D3, one flip, reads 1000, FAIL; A/B still pass. This detects the specified pattern at cost of one extra bit, not a universal guarantee.

**Content references:** C4.3.O04, C4.3.O07

**Completion evidence:** One genuine open prediction opportunity; afterwards C containing D2 but not D3, reading 1000 and FAILING with A and B still passing, linked to the odd-count condition and limited to this change, with no correctness gate.

**Selected facts:** base, candidate_A_construction, candidate_A_target, rule

**Question:** What do you predict Group C will report for this change, and what is your reasoning?

**Initial premises:** Candidate A adds R=0 and even-parity Group C=(D1,D2,D4,R), valid 1100010. Instructor flips D2 and D3, R unchanged, received 1010010.

**Caps (question / hint 1 / hint 2 / FINAL):** 45 / 30 / 35 / 70 words.

**Prompt visual:** Candidate A only: new Group C D1,D2,D4,R, R=0. Valid 1100010 → received 1010010, D2 and D3 highlighted as instructor-known flips, R unchanged. Hide C extracted bits, flip count, check result and detection outcome.

**Completed visual:** Candidate A only: new Group C D1,D2,D4,R, R=0. Valid 1100010 → received 1010010, D2 and D3 flipped, R unchanged. Group A and B 2 flips each PASS; C reads 1000, 1 flip, FAIL. One additional bit.

#### C4.3-P2-M03

**Teaching goal:** Ask the stored comparison and prediction for Candidate B. After the response explain B is alternative, S=1 from selected data 10, initially valid 1100011, received 1010011. C contains both flips, reads 011, two ones, PASS, as do A/B; A had one flip in C and detected. Both cost one extra bit. Added group does not always catch target; B is not globally useless.

**Content references:** C4.3.O04, C4.3.O05, C4.3.O03

**Completion evidence:** One genuine open response opportunity; afterwards B's group holding both flips, reading 011 and PASSING, contrasted with A's single-flip failure, both costing one bit, and the statement that B is not useless for every change, with no correctness gate; Candidate B stated as the counterexample to the claim that any added group catches the change.

**Selected facts:** base, candidate_B_construction, candidate_B_target, comparison, rule

**Question:** Compare this new group's membership with Candidate A's. What do you expect it to report for this change, and why?

**Initial premises:** Alternative Candidate B adds S=1 and even-parity C=(D2,D3,S), valid 1100011. D2 and D3 flip with S unchanged, received 1010011. Candidate A C=(D1,D2,D4,R).

**Caps (question / hint 1 / hint 2 / FINAL):** 50 / 30 / 35 / 80 words.

**Prompt visual:** Alternative Candidate B, not simultaneous with A: C D2,D3,S; S=1, valid 1100011 → 1010011, D2 and D3 flipped, S unchanged. Show Candidate A membership for comparison; hide B new-group count, reading, check result and detection outcome.

**Completed visual:** Candidate B only: new Group C D2,D3,S, S=1. Valid 1100011 → received 1010011, D2 and D3 flipped, S unchanged. Group A/B 2 flips each PASS; C reads 011, 2 flips, PASS. One additional bit. Compare Candidate A C one flip FAIL.

#### C4.3-P2-M04

**Teaching goal:** Present the claim and ask the stored evaluation question. A proposal to compare both designs on a different common error pattern is a useful response; do not require invention of the specific counterexample. In FINAL work D1,D2,Q: A receives 0000000 (2,2,2 all pass); B 0000001 (A/B two each pass, C one fails). Both cost one bit. Reverse outcome refutes universal superiority; neither shown optimal.

**Content references:** C4.3.O04, C4.3.O05, C4.3.O06, C4.3.O07

**Completion evidence:** One genuine open response opportunity; afterwards the counterexample D1+D2+Q explained with per-group flip counts for both designs (A misses, B catches), the conclusion that neither is better for every change or shown optimal, and the cost of each extra bit, with no correctness gate.

**Selected facts:** comparison, reverse

**Question:** A teammate says Candidate A is simply the better design. How would you test that claim, and what would count as evidence?

**Initial premises:** Both alternative designs add one transmitted bit. For D2 and D3 flipping, Candidate A detects and Candidate B misses. Do not provide the second error pattern before the response.

**Caps (question / hint 1 / hint 2 / FINAL):** 45 / 30 / 35 / 90 words.

**Prompt visual:** For D2 and D3 flipping, two alternatives each cost one bit: Candidate A, C D1,D2,D4,R, new group 1 flip FAIL, detected; Candidate B, C D2,D3,S, new group 2 flips PASS, missed. Original A and B pass in both.

**Completed visual:** Compact two-design, two-pattern table. For D2/D3: Candidate A A/B/C counts 2,2,1 (PASS,PASS,FAIL), detected; Candidate B 2,2,2 all PASS, missed. For D1,D2,Q: Candidate A received 0000000, 2,2,2 all PASS, missed; Candidate B received 0000001, 2,2,1 PASS,PASS,FAIL, detected. Both add one transmitted bit. Instructor-known histories; added bits unchanged.

#### C4.3-P2-M05

**Teaching goal:** Introduce unfamiliar X/Y arrangement fully before asking the stored prediction/design question. After the response explain X1/T flips give 000101; X has two flips, reads 000 PASS; Y zero, reads 0011 PASS, so missed. A new initially valid group needs exactly one of X1 and T with its own bit unchanged. Contrast X1 alone, 000111, X FAIL/Y PASS. General principle transfers without rows or columns.

**Content references:** C4.3.O01, C4.3.O02, C4.3.O03, C4.3.O07

**Completion evidence:** One genuine open response opportunity; afterwards X holding both flips (PASS), Y holding none (PASS), the change undetected, the condition that an added group must contain exactly one of X1 and T, and the X1-only contrast, delivered with no correctness gate. The added-group condition assumes that its own new checking bit is not flipped.

**Selected facts:** transfer_base, transfer_one, transfer_two, transfer_criterion, rule

**Question:** What will the two checks report for this change, and what would a new group need to contain in order to catch it?

**Initial premises:** Even parity. Data X1,X2,X3,X4 and checking bits T,U, in that order; valid 100111. Group X=(X1,X3,T), Group Y=(X2,X3,X4,U), both initially pass. Instructor flips X1 and T, giving 000101. Assume any new checking bit stays unchanged.

**Caps (question / hint 1 / hint 2 / FINAL):** 60 / 30 / 35 / 95 words.

**Prompt visual:** Unfamiliar arrangement: labelled X1,X2,X3,X4,T,U; valid 100111, Group X X1,X3,T, Group Y X2,X3,X4,U, even parity. Instructor flips X1,T → 000101. Hide both changed-frame outcomes and added group membership solution.

**Completed visual:** Unfamiliar arrangement X1,X2,X3,X4,T,U, valid 100111; Group X X1,X3,T =101 PASS, Y X2,X3,X4,U=0011 PASS. Instructor-known X1 alone → 000111, X 1 flip FAIL, Y 0 PASS; X1,T → 000101, X 2 flips PASS, Y 0 PASS. Added group must contain exactly one of X1 and T (own new checking bit unchanged).

### P3

#### C4.3-P3-M01

**Teaching goal:** Hold valid 110001, D2/D3 flip to 101001 and even rule fixed. Existing A/B each have two flips and pass. Compare an initially valid new group with neither (0 PASS), both (2 PASS), exactly one (1 FAIL), its new checking bit unchanged. Membership changes the result; more groups alone do not guarantee detection.

**Content references:** C4.3.O03, C4.3.O04

**Completion evidence:** Existing groups' results with two flips each; new-group cases (zero flips PASS, two flips PASS, one flip FAIL) contrasted; what-changes and what-stays-the-same stated; membership identified as what decides whether an added group helps; the existing two groups cited as showing that the number of groups alone does not guarantee detection.

**Selected facts:** base, target, criterion, rule

**Cap:** 80 words.

**Prompt visual:** None.

**Completed visual:** Instructor history 110001 → 101001, D2 and D3 highlighted; Group A and Group B membership and 2 flips each, both PASS. No added-group answer. Compact comparison for new group: neither flipped position (0 flips PASS), both (2 PASS), exactly one (1 FAIL); new checking bit unchanged, extended frame initially valid.

#### C4.3-P3-M02

**Teaching goal:** Contrast original 101001 (A/B both pass, missed) with Candidate A extended 1100010 → 1010010 under the same D2/D3 change and even rule. C=(D1,D2,D4,R), R=0, contains one flip, reads 1000 FAIL. Original groups unchanged; added group changes outcome at one-bit cost. Detection is for this pattern only.

**Content references:** C4.3.O04, C4.3.O07

**Completion evidence:** Original result (A and B pass, change missed) versus Candidate A result (C holds one flip, reads 1000, FAILS) contrasted; one extra bit noted; difference attributed to C's membership; conclusion limited to this change.

**Selected facts:** base, target, candidate_A_construction, candidate_A_target, rule

**Cap:** 80 words.

**Prompt visual:** None.

**Completed visual:** Candidate A only: new Group C D1,D2,D4,R, R=0. Valid 1100010 → received 1010010, D2 and D3 flipped, R unchanged. Group A and B 2 flips each PASS; C reads 1000, 1 flip, FAIL. One additional bit. Also show original six-bit received frame 101001, A/B PASS, missed.

#### C4.3-P3-M03

**Teaching goal:** Contrast alternative designs with the same D2/D3 flips, original groups passing, even rule and one-bit cost. A adds R=0, C=(D1,D2,D4,R), one flip, reads 1000 FAIL; B adds S=1, C=(D2,D3,S), two flips, reads 011 PASS. Membership changes effectiveness; B refutes any added group catching this target, not evidence of global uselessness.

**Content references:** C4.3.O04, C4.3.O05, C4.3.O06

**Completion evidence:** Both candidates' new-group readings and results contrasted (1, 0, 0, 0 FAIL versus 0, 1, 1 PASS); one-versus-two flipped positions identified as the difference; B's group seeing an even count and adding no detection for this change; no claim about B overall; Candidate B stated as the counterexample to the claim that any added group catches the change.

**Selected facts:** candidate_A_construction, candidate_A_target, candidate_B_construction, candidate_B_target, comparison, rule

**Cap:** 90 words.

**Prompt visual:** None.

**Completed visual:** For D2 and D3 flipping, two alternatives each cost one bit: Candidate A, C D1,D2,D4,R, new group 1 flip FAIL, detected; Candidate B, C D2,D3,S, new group 2 flips PASS, missed. Original A and B pass in both. New group readings: Candidate A 1000; Candidate B 011. Extended received frames 1010010 and 1010011 respectively.

#### C4.3-P3-M04

**Teaching goal:** Compare both designs under D2/D3 and D1,D2,Q flips, holding original groups, even rule and one-bit cost fixed. First pattern: A counts 2,2,1 (detects), B 2,2,2 (misses). Second: A 2,2,2 (misses), B 2,2,1 (detects). Membership interacts with pattern; which design detects changes. Neither general superiority claim nor optimality is warranted.

**Content references:** C4.3.O03, C4.3.O04, C4.3.O05, C4.3.O06, C4.3.O07

**Completion evidence:** Both changes contrasted for both designs with per-group flip counts and outcomes; what stays the same (cost, rule) and what changes (which design catches the change) stated; both 'A is better' and 'B is better' rejected as general claims; no optimality claim.

**Selected facts:** comparison, reverse

**Cap:** 95 words.

**Prompt visual:** None.

**Completed visual:** Compact two-design, two-pattern table. For D2/D3: Candidate A A/B/C counts 2,2,1 (PASS,PASS,FAIL), detected; Candidate B 2,2,2 all PASS, missed. For D1,D2,Q: Candidate A received 0000000, 2,2,2 all PASS, missed; Candidate B received 0000001, 2,2,1 PASS,PASS,FAIL, detected. Both add one transmitted bit. Instructor-known histories; added bits unchanged.

#### C4.3-P3-M05

**Teaching goal:** Define unfamiliar valid even-parity X/Y arrangement with data X1–X4, T/U, frame 100111, X=(X1,X3,T), Y=(X2,X3,X4,U). Contrast X1 alone (000111, Group X: one flip FAIL; Group Y: zero PASS) with X1/T (000101, Group X: two flips PASS; Group Y: zero PASS). Hold rule, arrangement and X1 flip fixed; second flip makes X even. Unlike D2/D3 in both original groups, both flips are only in X. Added group needs exactly one of X1/T, own new bit unchanged.

**Content references:** C4.3.O01, C4.3.O02, C4.3.O03, C4.3.O07

**Completion evidence:** Both X/Y changes contrasted with results and per-group flip counts (X1 alone: X one flip FAIL; X1 and T: X two flips PASS, Y none PASS); the same-group versus both-groups distinction stated; the added-group condition stated. The added-group condition assumes that its own new checking bit is not flipped.

**Selected facts:** transfer_base, transfer_one, transfer_two, transfer_criterion, rule

**Cap:** 100 words.

**Prompt visual:** None.

**Completed visual:** Unfamiliar arrangement X1,X2,X3,X4,T,U, valid 100111; Group X X1,X3,T =101 PASS, Y X2,X3,X4,U=0011 PASS. Instructor-known X1 alone → 000111, X 1 flip FAIL, Y 0 PASS; X1,T → 000101, X 2 flips PASS, Y 0 PASS. Added group must contain exactly one of X1 and T (own new checking bit unchanged).

## Verified fact library


### C4.1

**structure:** Single parity checks one complete group of transmitted bits. Full 2D parity checks complete rows and columns, including checking cells and the shared corner. A checking group is an explicitly agreed set of transmitted positions whose complete bits must satisfy an agreed even- or odd-parity rule. Groups need not follow geometry and may overlap. Sender and receiver agree membership and rule; this is still parity checking, not a new algorithm. Defining groups does not establish detection effectiveness.

**data:** Even parity. Original data 1100 at positions D1, D2, D3, D4 respectively (D labels name data positions).

**group_a:** Group A contains D1, D2, D3 and checking bit P, not D4. Data 110 has two ones; P=0 makes complete group 1100, two ones, PASS. Proposed P=1 would make 1101, three ones, FAIL before transmission: a construction mistake, not a transmission error.

**group_b:** Group B contains D2, D3, D4 and its checking bit Q. Data 100 has one one; Q=1 makes complete group 1001, two ones, PASS. Group A (D1,D2,D3,P) is 1100, two ones, PASS. D2 and D3 belong to both groups; D1 and P only to A; D4 and Q only to B. Transmit D1,D2,D3,D4,P,Q in that order: 110001.

**receiver:** Received frame 110001; agreed even parity and lists A=(D1,D2,D3,P), B=(D2,D3,D4,Q). Receiver selects A=1100 and B=1001, each two ones, PASS. It has received bits, agreed membership and rule, not a pristine original or known flip history. Sender chooses checking values; receiver checks received values. All checks passing shows rules hold, not proof of unchanged transmission.

**C4.1-P2-M01_question_premises:** Single parity checks a complete frame; full 2D parity checks each complete row and column. Now imagine checks covering different selections of positions along a line, with some positions in more than one selection.

**C4.1-P2-M02_question_premises:** Even parity. Data positions D1,D2,D3,D4 contain 1,1,0,0. Group A contains D1,D2,D3 and checking bit P; D4 is excluded.

**C4.1-P2-M03_question_premises:** Even parity. Data D1,D2,D3,D4 = 1100. A lists D1,D2,D3,P with P=0. A second group B lists D2,D3,D4 and its checking bit Q, whose value is not yet shown.

**C4.1-P2-M04_question_premises:** Receiver gets 110001 in order D1,D2,D3,D4,P,Q. Even parity; A lists D1,D2,D3,P; B lists D2,D3,D4,Q.

**C4.1-P2-M05_question_premises:** Recall single parity, full two-dimensional parity and the selected A/B lists. Refer to these three arrangements by name.

### C4.2

**base:** Initially valid even-parity frame 110001 in order D1,D2,D3,D4,P,Q; D1–D4 data, P and Q checking bits. A=(D1,D2,D3,P) reads 1100, B=(D2,D3,D4,Q) reads 1001; two ones each, PASS. D1/P belong only to A, D2/D3 to both, D4/Q only to B.

**receiver:** A flip is a transmitted position changing from 0 to 1 or 1 to 0 in transit, not a sender construction mistake. The instructor knows the constructed history; the receiver has the received bits and agreed group memberships and parity rules, not the pristine original or the known history.

**rule:** Starting from satisfied parity rules (even or odd), an odd count of flipped transmitted positions in a complete group reverses its parity and makes it fail; an even count preserves it. A nonzero error pattern is detected exactly when at least one group fails (odd flip count); it escapes exactly when every group passes (even flip count). Count flips per group, including checking bits, not total flips or number of received ones. All passing does not prove unchanged transmission.

**case_A:** Instructor constructs flips at D1 from valid 110001, received 010001. Group A: 0100, 1 ones, 1 flipped positions, FAIL. Group B: 1001, 2 ones, 0 flipped positions, PASS. Corruption detected.

**case_B:** Instructor constructs flips at D2 from valid 110001, received 100001. Group A: 1000, 1 ones, 1 flipped positions, FAIL. Group B: 0001, 1 ones, 1 flipped positions, FAIL. Corruption detected.

**case_C:** Instructor constructs flips at P from valid 110001, received 110011. Group A: 1101, 3 ones, 1 flipped positions, FAIL. Group B: 1001, 2 ones, 0 flipped positions, PASS. Corruption detected.

**case_D:** Instructor constructs flips at D1, D2 from valid 110001, received 000001. Group A: 0000, 0 ones, 2 flipped positions, PASS. Group B: 0001, 1 ones, 1 flipped positions, FAIL. Corruption detected.

**case_E:** Instructor constructs flips at D2, D3 from valid 110001, received 101001. Group A: 1010, 2 ones, 2 flipped positions, PASS. Group B: 0101, 2 ones, 2 flipped positions, PASS. Corruption undetected.

**case_F:** Instructor constructs flips at D1, D2, D4 from valid 110001, received 000101. Group A: 0000, 0 ones, 2 flipped positions, PASS. Group B: 0011, 2 ones, 2 flipped positions, PASS. Corruption undetected.

**case_G:** Instructor constructs flips at D1, D2, D3 from valid 110001, received 001001. Group A: 0010, 1 ones, 3 flipped positions, FAIL. Group B: 0101, 2 ones, 2 flipped positions, PASS. Corruption detected.

**C4.2-P2-M01_question_premises:** Valid even-parity 110001, both checks pass. A=(D1,D2,D3,P), B=(D2,D3,D4,Q). A flip is a transmitted bit changing value in transit, not a sender construction mistake.

**C4.2-P2-M02_question_premises:** Even parity; A=(D1,D2,D3,P), B=(D2,D3,D4,Q). Instructor flips D2 from 1 to 0 in valid 110001, giving 100001.

**C4.2-P2-M03_question_premises:** Both cases start from valid even-parity 110001. A=(D1,D2,D3,P), B=(D2,D3,D4,Q). First change flips D1 and D2, giving 000001; second flips D2 and D3, giving 101001.

**C4.2-P2-M04_question_premises:** Six previous changes: D1 alone, D2 alone, P alone, D1 and D2 were caught; D2 and D3, D1 and D2 and D4 were missed. The supplied comparison gives their per-group counts and results but not the generalized rule.

**C4.2-P2-M05_question_premises:** A classmate claims: If an odd number of bits flip, the checks will always catch it. Refer to previously worked examples; do not supply the counterexample before the response.

### C4.3

**base:** Initially valid even-parity frame 110001 in order D1,D2,D3,D4,P,Q; D1–D4 data, P and Q checking bits. A=(D1,D2,D3,P) reads 1100, B=(D2,D3,D4,Q) reads 1001; two ones each, PASS. D1/P belong only to A, D2/D3 to both, D4/Q only to B.

**receiver:** A flip is a transmitted position changing from 0 to 1 or 1 to 0 in transit, not a sender construction mistake. The instructor knows the constructed history; the receiver has the received bits and agreed group memberships and parity rules, not the pristine original or the known history.

**rule:** Starting from satisfied parity rules (even or odd), an odd count of flipped transmitted positions in a complete group reverses its parity and makes it fail; an even count preserves it. A nonzero error pattern is detected exactly when at least one group fails (odd flip count); it escapes exactly when every group passes (even flip count). Count flips per group, including checking bits, not total flips or number of received ones. All passing does not prove unchanged transmission.

**target:** Instructor flips D2 and D3, valid 110001 becomes 101001; A and B each contain two flips and pass. Corruption escapes both checks.

**criterion:** For the specified D2 and D3 error, an added complete initially valid group must contain exactly one of D2 and D3 to fail, assuming its own new checking bit does not flip. Neither (zero flips) or both (two flips) preserves parity. Adding checks alone does not guarantee improved detection.

**candidate_A_construction:** Candidate A is an alternative design adding one transmitted checking bit R and even-parity Group C = D1, D2, D4, R. Its selected data bits are 110, 2 ones, so R=0. Complete group 1100 passes, valid extended frame 1100010. Original groups A and B unchanged.

**candidate_A_target:** Instructor flips D2 and D3 with R unchanged: 1100010 becomes 1010010. Original A and B each contain two flips and pass. New Group C contains 1 flipped position(s), reads 1000 with 1 ones, FAIL. This pattern is detected.

**candidate_B_construction:** Candidate B is an alternative design adding one transmitted checking bit S and even-parity Group C = D2, D3, S. Its selected data bits are 10, 1 ones, so S=1. Complete group 101 passes, valid extended frame 1100011. Original groups A and B unchanged.

**candidate_B_target:** Instructor flips D2 and D3 with S unchanged: 1100011 becomes 1010011. Original A and B each contain two flips and pass. New Group C contains 2 flipped position(s), reads 011 with 2 ones, PASS. This pattern is undetected; not evidence of global uselessness.

**comparison:** Candidate A and Candidate B are mutually exclusive alternatives, not simultaneous additions. Both add one bit. For D2 and D3 flipping, Candidate A detects (Group C one flip, FAIL); Candidate B misses (Group C two flips, PASS). Same original groups and pattern, different added membership. No universal superiority or optimality follows.

**reverse:** For the same second pattern, instructor flips D1, D2 and Q with added bits unchanged. Candidate A: 1100010 becomes 0000000, A/B/C each two flips, all PASS, missed. Candidate B: 1100011 becomes 0000001, A and B two flips each PASS, C one flip (D2) FAIL, detected. The winner reverses; both cost one bit. Neither is shown universally better or optimal.

**transfer_base:** Unfamiliar even-parity arrangement: X1,X2,X3,X4 are data and T,U checking bits. Order X1,X2,X3,X4,T,U; valid frame 100111. Group X=(X1,X3,T) reads 101; Group Y=(X2,X3,X4,U) reads 0011; both two ones, PASS.

**transfer_one:** Instructor flips X1 only: 100111 becomes 000111. X one flip reads 001, FAIL; Y zero flips reads 0011, PASS; detected.

**transfer_two:** Instructor flips X1 and T: 100111 becomes 000101. X two flips reads 000, PASS; Y zero flips reads 0011, PASS; undetected. Both flips in X and neither in Y, unlike D2/D3 in both original groups.

**transfer_criterion:** To catch the specified X1 and T pattern, an additional initially valid group must contain exactly one of X1 and T, assuming its new checking bit stays unchanged. The same per-group principle applies in the unfamiliar arrangement.

**C4.3-P2-M01_question_premises:** Valid even-parity 110001 changes to 101001 when D2 and D3 flip. A and B each hold two flips and pass. Designers plan one new group; its own checking bit will not flip.

**C4.3-P2-M02_question_premises:** Candidate A adds R=0 and even-parity Group C=(D1,D2,D4,R), valid 1100010. Instructor flips D2 and D3, R unchanged, received 1010010.

**C4.3-P2-M03_question_premises:** Alternative Candidate B adds S=1 and even-parity C=(D2,D3,S), valid 1100011. D2 and D3 flip with S unchanged, received 1010011. Candidate A C=(D1,D2,D4,R).

**C4.3-P2-M04_question_premises:** Both alternative designs add one transmitted bit. For D2 and D3 flipping, Candidate A detects and Candidate B misses. Do not provide the second error pattern before the response.

**C4.3-P2-M05_question_premises:** Even parity. Data X1,X2,X3,X4 and checking bits T,U, in that order; valid 100111. Group X=(X1,X3,T), Group Y=(X2,X3,X4,U), both initially pass. Instructor flips X1 and T, giving 000101. Assume any new checking bit stays unchanged.
