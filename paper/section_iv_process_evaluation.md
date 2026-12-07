# Section IV: Process Recognition Evaluation

## Evaluation scope

The process recognition pipeline was evaluated on a 100-sentence agricultural development benchmark. The benchmark contains individual and multi-step agricultural processes, negated and conditional statements, hypothetical actions, and non-agricultural control sentences. The results below describe this benchmark and should be interpreted as development or diagnostic results. They should not be presented as held-out test performance unless the benchmark was kept separate from system development and tuning.

## Process and status results

| Metric | Result |
|---|---:|
| Test sentences | 100 |
| Process detection precision | 84.8% |
| Process detection recall | 68.3% |
| Process detection F1 score | 75.7% |
| Status detection accuracy | 82/90 (91.1%) |

The system achieved 84.8% precision, 68.3% recall, and an F1 score of 75.7% for process detection. Status detection was correct for 82 of the 90 cases with an applicable labeled status, for an accuracy of 91.1%. The difference between precision and recall indicates that missed processes remain a notable issue. Fine-grained distinctions between related agricultural processes also contributed to errors.

## Video availability

| Measure | Result |
|---|---:|
| Sign concepts requested | 337 |
| Concepts with an available video | 258 |
| Video availability | 76.6% |

Video availability is calculated as 258 available clips out of 337 requested sign concepts. This measures whether a clip exists for a concept. It does not measure whether the gloss is linguistically correct, whether the playlist order is correct, or whether a viewer understands the resulting signs.

## Report-ready summary

The system was evaluated on a 100-sentence agricultural development benchmark containing individual and multi-step processes, negative and conditional statements, hypothetical actions, and non-agricultural control cases. Process detection achieved 84.8% precision, 68.3% recall, and an F1 score of 75.7%. Status detection was correct for 82 of 90 labeled cases (91.1%). Of 337 requested sign concepts, videos were available for 258 (76.6%). The results indicate that process omissions and fine-grained process distinctions remain areas for improvement. These measurements are diagnostic results on a development benchmark and do not establish held-out generalization performance. Video availability indicates clip coverage only; it does not evaluate gloss correctness, playlist order, or sign translation quality.
