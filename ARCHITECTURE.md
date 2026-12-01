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

The reproducible harness is `scripts/evaluate_benchmark.py`. It evaluates the original 16-case benchmark and a 39-case manually reviewed extension. Process IDs are compared as multisets per case. The status metric checks the first event only. Video coverage counts the emitted ideal concepts with `video_available: True`.

On these 55 cases, the current configuration recorded **100.0% precision, 100.0% recall, and 100.0% F1** (58 process events), with **100.0% status accuracy** (48/48 labeled cases). The video catalogue covered **30/75 ideal concept occurrences (40.0%)**.

| Run | Precision | Recall | F1 |
|---|---:|---:|---:|
| Full pipeline | 100.0% | 100.0% | 100.0% |
| BART disabled | 100.0% | 100.0% | 100.0% |
| Semantic weight zero, redistributed | 94.8% | 94.8% | 94.8% |

BART did not change measured process accuracy on this benchmark. Removing the semantic weight reduced F1 by about 5 percentage points. A bounded search over nearby weights and thresholds found no candidate above the current 100% F1, so the original weights and thresholds were retained. Per-process results, mismatch output, and the before/after calibration table are in `dataset/eval_report.md`.

These are results on a small benchmark whose candidates were manually checked against current detector output. They are diagnostic results, not a held-out generalization estimate. The known issues file records candidate process families that were not included as correct benchmark labels because the detector missed or misclassified them.

A follow-up pass moved six of the original sixteen known-issue cases (pest scouting, disease management, crop rotation, dairy farming, poultry farming, nursery management) into the verified benchmark after finding and fixing their actual causes: narrow `object_concepts` in `agro_process_metadata.csv` (the curated object list did not include the nouns a natural sentence would actually use, e.g. PEST_SCOUTING only listed "pest", not "crop"/"field"), missing action lemmas for verbs the detector could already recognize (e.g. "raise"/"rear" were valid action words globally but not listed under DAIRY_FARMING/POULTRY_FARMING/NURSERY_MANAGEMENT), and a lemmatizer bug in `process_detector.normalize_word` where the plural-stripping rule required a word longer than 4 characters, so exactly-4-letter plurals such as "cows" never normalized to "cow" and silently failed every object match. Ten known issues remain open; see below.

## Scope and limitations

- The dataset is frozen for this submission. The current workspace contains 125 video files, 196 process catalogue rows, 196 process metadata rows, and 120 lexical term rows. The catalogue is larger than the directly available clip set, so concept coverage is incomplete.
- The benchmark covers 55 cases and is not a large held-out corpus. The 100% result should not be presented as expected performance on unseen sentences.
- Ten known issues remain in `dataset/process_recognition_known_issues.csv`: composting, rainwater-harvesting wording variants, drainage management, pruning, drying, grain storage wording, packaging, and transportation are all cases where the detector either finds no event for a clearly agricultural action, or where a post-harvest sub-process (drying/storage/transportation) loses to the broader HARVESTING process because none of those sub-processes has an exclusivity gate the way IRRIGATION/FERTILIZATION variants do. One case (cattle management via "ensured regular veterinary check-ups") was deliberately left unfixed: the only available fix was adding a generic verb like "ensure" to the global action vocabulary, which was judged too likely to cause false positives elsewhere. Fixing the post-harvest disambiguation properly needs the same parent/child exclusivity gating IRRIGATION and FERTILIZATION already have, extended to the HARVESTING family — left as scoped future work rather than a rushed scoring change.
- Concatenated clips have no coarticulation. Pose-landmark blending or a 3D avatar would be future work.
- ISL ordering is a rule-based SOV/topic-comment approximation. It does not model non-manual markers such as facial expression or head tilt, or classifiers. The output is clip concatenation rather than avatar synthesis.
- The scoring settings were checked against this manually reviewed 55-case benchmark. That sample size is too small to establish general optimality.
