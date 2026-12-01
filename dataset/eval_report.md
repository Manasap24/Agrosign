# Process Recognition Evaluation

Generated from 61 cases in `process_recognition_benchmark.csv` and `process_recognition_benchmark_extended.csv`.

## Overall process recognition

| Run | Precision | Recall | F1 | True positives | False positives | False negatives |
|---|---:|---:|---:|---:|---:|---:|
| Full pipeline | 100.0% | 100.0% | 100.0% | 64 | 0 | 0 |
| BART disabled | 100.0% | 100.0% | 100.0% | 64 | 0 | 0 |
| Semantic weight zero | 95.3% | 95.3% | 95.3% | 61 | 3 | 3 |

## Full pipeline by process ID

| Process ID | Precision | Recall | F1 |
|---|---:|---:|---:|
| BED_PREPARATION | 100.0% | 100.0% | 100.0% |
| COMPOSTING | 100.0% | 100.0% | 100.0% |
| CROP_ROTATION | 100.0% | 100.0% | 100.0% |
| DAIRY_FARMING | 100.0% | 100.0% | 100.0% |
| DISEASE_MANAGEMENT | 100.0% | 100.0% | 100.0% |
| DRAINAGE_MANAGEMENT | 100.0% | 100.0% | 100.0% |
| FERTILIZATION | 100.0% | 100.0% | 100.0% |
| FIELD_INSPECTION | 100.0% | 100.0% | 100.0% |
| FIELD_SELECTION | 100.0% | 100.0% | 100.0% |
| GOAT_REARING | 100.0% | 100.0% | 100.0% |
| GRAIN_STORAGE | 100.0% | 100.0% | 100.0% |
| HARVESTING | 100.0% | 100.0% | 100.0% |
| IRRIGATION | 100.0% | 100.0% | 100.0% |
| LAND_CLEARING | 100.0% | 100.0% | 100.0% |
| MANURING | 100.0% | 100.0% | 100.0% |
| MULCHING | 100.0% | 100.0% | 100.0% |
| NURSERY_MANAGEMENT | 100.0% | 100.0% | 100.0% |
| PEST_SCOUTING | 100.0% | 100.0% | 100.0% |
| POULTRY_FARMING | 100.0% | 100.0% | 100.0% |
| PRUNING | 100.0% | 100.0% | 100.0% |
| RAINWATER_HARVESTING | 100.0% | 100.0% | 100.0% |
| SEED_SOWING | 100.0% | 100.0% | 100.0% |
| SOIL_AMENDMENT | 100.0% | 100.0% | 100.0% |
| SOIL_MOISTURE_CONSERVATION | 100.0% | 100.0% | 100.0% |
| SOIL_MOISTURE_MONITORING | 100.0% | 100.0% | 100.0% |
| SOIL_PREPARATION | 100.0% | 100.0% | 100.0% |
| SOIL_TESTING | 100.0% | 100.0% | 100.0% |
| THRESHING | 100.0% | 100.0% | 100.0% |
| TRANSPLANTING | 100.0% | 100.0% | 100.0% |
| TRANSPORTATION | 100.0% | 100.0% | 100.0% |
| WEEDING | 100.0% | 100.0% | 100.0% |

## Bounded recalibration

| Candidate | Precision | Recall | F1 |
|---|---:|---:|---:|
| Current | 100.0% | 100.0% | 100.0% |
| Action +0.05, semantic -0.05 | 100.0% | 100.0% | 100.0% |
| Object +0.05, semantic -0.05 | 100.0% | 100.0% | 100.0% |
| Phrase +0.05, semantic -0.05 | 100.0% | 100.0% | 100.0% |
| Semantic +0.05, phrase -0.05 | 100.0% | 100.0% | 100.0% |
| Accept -0.05 | 100.0% | 100.0% | 100.0% |
| Accept +0.05 | 100.0% | 100.0% | 100.0% |
| Ambiguity margin -0.03 | 100.0% | 100.0% | 100.0% |
| Ambiguity margin +0.03 | 100.0% | 100.0% | 100.0% |
| BART trigger -0.05 | 100.0% | 100.0% | 100.0% |
| BART trigger +0.05 | 100.0% | 100.0% | 100.0% |

The current configuration was retained: no bounded candidate improved F1.

## Configuration before and after recalibration

| Configuration | Action | Object | Phrase | Semantic | Accept | Ambiguity margin | BART trigger | F1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Before | 0.35 | 0.20 | 0.20 | 0.25 | 0.48 | 0.06 | 0.55 | 100.0% |
| After: Current retained | 0.35 | 0.20 | 0.20 | 0.25 | 0.48 | 0.06 | 0.55 | 100.0% |

## Status and video coverage

- Status accuracy on labeled event cases (first event only): 54/54 (100.0%).
- Ideal sign concepts with an available video: 32/81 (39.5%).

## Full pipeline mismatches

No process-ID mismatches.

## Evaluation configuration

| Setting | Value |
|---|---:|
| `action` | 0.35 |
| `object` | 0.2 |
| `phrase` | 0.2 |
| `semantic` | 0.25 |
| `accept` | 0.48 |
| `ambiguity_margin` | 0.06 |
| `bart_trigger_score` | 0.55 |

## Known limitations

- This is a small, manually reviewed benchmark; its metrics are diagnostic and do not replace evaluation on a held-out corpus.
- Candidate recognition gaps are tracked separately in `process_recognition_known_issues.csv` and were not labeled as correct benchmark cases.
- Video coverage measures catalogue availability for emitted ideal concepts; it does not measure signing quality or clip-to-clip transitions.
