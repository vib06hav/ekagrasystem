# C2 Claim Extraction (Workstream E)

Evidence class: **heuristic** (deterministic regex/rule extraction). **Not** a semantic/LLM extractor; no model verifies a model.

## Design
Extraction (`extract_claims`) is separate from verification (`verify_claims`). The original output is never altered; every claim keeps its source sentence.
* **Sentence split**, then **modality**: `question` (ends with `?`, including quoted `?”`, or starts `Ask:`), `hypothetical` (if/suppose/imagine/would/might/what if), `refuted` ("Unsupported: …", "Myth: …") → *not asserted*, no claims extracted.
* **Subject binding**: a count/parity/result claim binds to the nearest preceding frame in the sentence (confidence high), to a following frame ≤25 chars (medium), to the last frame of the previous sentence when the sentence uses "it / this frame" (medium); otherwise `UNVERIFIABLE` and non-critical (ambiguity is never promoted to a verdict).
* **Negation**: looked up in the 35 characters before the match (not/never/cannot/without/inability/unable/…), flipping polarity; negative-form rule patterns avoid double negation.
* **Paraphrase** handled: digits vs words, "ones/1s/set bits", "has/contains/with", "passes/satisfies/is valid", "becomes/→/turns into/gives".
* Output is a list of `Claim{category, attribute, subject, asserted, polarity, confidence, critical, verdict, reason, evidence_refs}`.

## Limits (not yet validated on real model output)
* Coverage is pattern-defined; unseen phrasings can slip through unverified (false negatives).
* Pronoun resolution is shallow; multi-frame sentences with ambiguous subject degrade to UNVERIFIABLE or "any pair" matching.
* Negation scope beyond 35 characters is not modelled.
* Only the deterministic fake provider was used; **real-model validation: not yet validated**. The recommended next step is an offline replay of *recorded* real Tutor outputs (once the owner approves provider use) to measure extraction recall.
