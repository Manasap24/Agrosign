# AgroSign AI Architecture and Evaluation

## Translation pipeline

```mermaid
flowchart LR
    A[English text] --> B[Sentence splitting]
    B --> C[Clause and temporal splitting]
    C --> D[Event feature extraction<br/>agent, action, patient, method,<br/>polarity, condition, temporal relation]
    D --> E[Process scoring<br/>action + object + phrase + semantic]
    E --> F{Accepted candidate<br/>and confidence gate}
    F -->|uncertain only| G[BART entailment check<br/>verification metadata]
    F -->|clear| H[Keep rule and embedding choice]
    G --> I[Keep first-stage choice]
    H --> I
    I --> J[ISL gloss ordering<br/>and event sequencing]
    J --> K[Ideal sign sequence]
    K --> L[Video resolver]
    L --> M[Renderable clips]
    L --> N[Missing concepts and parent fallbacks]
```

The text endpoint in `src/main.py` calls `translate_manual()` in `src/manual_translator.py`. Sentence splitting is handled by spaCy. The process detector extracts event features, splits coordinated actions and temporal references, and ranks process profiles using action, object, phrase, and sentence-embedding evidence. Thresholds reject weak or ambiguous candidates. BART is called only for uncertain, shortlisted candidates. The selected process is then ordered into an ISL gloss sequence and passed to the video resolver.

The resolver keeps the intended `ideal_sign_sequence` even when a required clip is absent. It separately returns renderable clips, missing concepts, fallbacks, and diagnostics so the response can show the coverage gap.

## Design decisions

### BART verifies; it does not select

BART is a gated verifier. Strong first-stage candidates bypass it; uncertain candidates are sent with a short list of rule-compatible labels. BART may report support or doubt, but it cannot replace or reject the action/object/phrase/embedding choice. This limits the influence of a general-domain NLI model on an agricultural label decision.

### Ideal and renderable sequences are separate

The system records the concepts the sentence should express independently from the clips currently available. Missing concepts remain visible in the response and can be prioritized for later catalogue growth. Parent-concept fallbacks are reported explicitly.

### Negative events fail safely

The general lexical alias `not` is not treated as a dedicated polarity modifier. If no approved polarity clip is available, the resolver withholds the process clips for a negative event and emits `UNREPRESENTED_NEGATION`. The lexical catalogue and video directory include a `not`-named term clip, but the backend does not use that alias as proof of an approved negation sign.

## Evaluation

The reproducible harness is `scripts/evaluate_benchmark.py`. It evaluates the original 16-case benchmark and a 45-case manually reviewed extension. Process IDs are compared as multisets per case. The status metric checks the first event only. Video coverage counts the emitted ideal concepts with `video_available: True`.

On these 61 cases, the current configuration recorded **100.0% precision, 100.0% recall, and 100.0% F1** (64 process events), with **100.0% status accuracy** (54/54 labeled cases). The video catalogue covered **32/81 ideal concept occurrences (39.5%)**.

| Run | Precision | Recall | F1 |
|---|---:|---:|---:|
| Full pipeline | 100.0% | 100.0% | 100.0% |
| BART disabled | 100.0% | 100.0% | 100.0% |
| Semantic weight zero, redistributed | 95.3% | 95.3% | 95.3% |

BART did not change measured process accuracy on this benchmark. Removing the semantic weight reduced F1 by about 5 percentage points. A bounded search over nearby weights and thresholds found no candidate above the current 100% F1, so the original weights and thresholds were retained. Per-process results, mismatch output, and the before/after calibration table are in `dataset/eval_report.md`.

These are results on a small benchmark whose candidates were manually checked against current detector output. They are diagnostic results, not a held-out generalization estimate. The known issues file records candidate process families that were not included as correct benchmark labels because the detector missed or misclassified them.

Two follow-up passes moved twelve of the original sixteen known-issue cases into the verified benchmark after finding and fixing their actual causes, rather than guessing at fixes:

- **Narrow `object_concepts`.** Several processes' curated object lists in `agro_process_metadata.csv` only contained the process's own gerund (e.g. PRUNING's only listed object was `"pruning"`, not `"plant"`/`"tree"`/`"branch"`), so a natural sentence using real nouns could never match. Fixed for PEST_SCOUTING, DISEASE_MANAGEMENT, PRUNING, DRYING, PACKAGING, TRANSPORTATION, DRAINAGE_MANAGEMENT.
- **Missing action lemmas for already-recognized verbs.** Some processes were missing action lemmas (e.g. "raise"/"rear") that were already valid globally but not listed under that process (DAIRY_FARMING, POULTRY_FARMING, NURSERY_MANAGEMENT, CROP_ROTATION, DISEASE_MANAGEMENT, DRAINAGE_MANAGEMENT, RAINWATER_HARVESTING).
- **A lemmatizer bug.** `process_detector.normalize_word`'s plural-stripping rule required a word longer than 4 characters, so exactly-4-letter plurals such as "cows" never normalized to "cow" and silently failed every object match (fixed DAIRY_FARMING recognition).
- **A systemic gap in the global action vocabulary.** A scan of every process's `action_lemmas` against the global `ACTION_WORDS` set (the gate deciding whether any verb is even considered a domain-verb candidate) found over 40 catalogued processes whose own action lemma was never added to that global set — meaning their action verb was invisible to the detector regardless of how good their object evidence was. Added the verbs needed to close the currently-tracked known issues (`compost`, `pack`, `store`, `transport`, `improve`, with inflections), which also surfaced and fixed a latent bug: a clause like "Finally, harvest the mature crop and store the grain safely." was previously detected as one HARVESTING event only, silently dropping the coordinated storage action; it is now correctly split into HARVESTING + GRAIN_STORAGE (the page-length benchmark's expected sequence was updated to include this newly-correct event). The remaining ~35 affected processes were left unaddressed since there was no way to verify each one against real sentences without new test authorship beyond this pass's scope.
- **A verb/adjective collision, deliberately left unfixed.** Adding bare `"dry"` to the global action vocabulary (to recognize DRYING) broke fronted-conditional clause splitting, because `"dry"` is also a common predicate adjective: "If the soil **is dry**, irrigate the field." started being misread as two coordinated actions. This was caught by the full regression suite and reverted rather than patched around; DRYING recognition needs a POS-aware fix (only treat "dry" as an action when spaCy tags it VERB and it is the clause root), which is scoped as future work rather than rushed. Four known issues remain open; see below.

## Scope and limitations

- The dataset is frozen for this submission. The current workspace contains 125 video files, 196 process catalogue rows, 196 process metadata rows, and 120 lexical term rows. The catalogue is larger than the directly available clip set, so concept coverage is incomplete.
- The benchmark covers 61 cases and is not a large held-out corpus. The 100% result should not be presented as expected performance on unseen sentences.
- Four known issues remain in `dataset/process_recognition_known_issues.csv`:
  - DRYING (two cases) needs a POS-aware action check rather than a vocabulary addition, as described above.
  - Packaging now resolves to a sibling catalogue entry (PRODUCE_PACKAGING) rather than the originally expected PACKAGING for one wording; which of the two near-duplicate processes is "more correct" for that sentence was not adjudicated, so it was left open rather than mislabeled.
  - Cattle management via "ensured regular veterinary check-ups" was deliberately left unfixed: the only available fix was adding a generic verb like "ensure" to the global action vocabulary, which was judged too likely to cause false positives elsewhere.
  - More broadly, roughly 35 other catalogued processes were found (by the same action-lemma audit) to have the same "action verb never added to the global vocabulary" gap, but were not individually fixed or verified in this pass — each would need its own test sentence checked against real detector output before being trusted, which is out of scope for a final submission pass. This is the single highest-leverage follow-up for anyone continuing this project.
- Concatenated clips have no coarticulation. Pose-landmark blending or a 3D avatar would be future work.
- ISL ordering is a rule-based SOV/topic-comment approximation. It does not model non-manual markers such as facial expression or head tilt, or classifiers. The output is clip concatenation rather than avatar synthesis.
- The scoring settings were checked against this manually reviewed 61-case benchmark. That sample size is too small to establish general optimality.
