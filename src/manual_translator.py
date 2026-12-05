"""Translate document text into ordered events and sign-video sequences."""

import re
from functools import lru_cache

from config import BASE_DIR
from isl_sequence import END_MARKERS, Resolver, build_vocabulary, event_context_signs, map_words
from preprocessing import split_sentences
from process_detector import _nlp, detect_process_many, normalize_word
from sign_sequence_generator import (
    generate_video_sequence,
    load_concept_metadata,
    load_sign_term_entries,
)


@lru_cache(maxsize=1)
def _gloss_resolver() -> Resolver:
    return Resolver(build_vocabulary(BASE_DIR / "dataset" / "agro_terms.csv"))


def _matches_temporal_reference(reference: dict, prior_event: dict) -> bool:
    """Require process and action agreement before resolving an event reference."""
    if reference.get("process_id") != prior_event.get("process_id"):
        return False
    reference_action = str(reference.get("action", "")).strip().lower()
    prior_action = str(prior_event.get("action", "")).strip().lower()
    if not reference_action or reference_action != prior_action:
        return False

    reference_patient = set(re.findall(r"[a-z0-9]+", str(reference.get("patient", "")).lower()))
    prior_patient = set(re.findall(r"[a-z0-9]+", str(prior_event.get("patient", "")).lower()))
    return not reference_patient or not prior_patient or bool(reference_patient & prior_patient)


def _term_signs(text: str, events: list[dict]) -> tuple[list[dict], list[dict]]:
    """Match mapped lexical terms to signs without creating process events."""
    if any(str(event.get("polarity", "positive")).lower() == "negative" for event in events):
        return [], []
    searchable = str(text).lower()
    searchable = re.sub(r"\b(before|after)\b.*$", lambda match: " " * len(match.group()), searchable)
    for event in events:
        condition = str(event.get("condition_text", "")).strip().lower()
        if condition:
            searchable = re.sub(
                r"(?<!\w)" + re.escape(condition) + r"(?!\w)",
                lambda match: " " * len(match.group()), searchable,
            )
    raw_words = re.findall(r"[a-z]+", searchable)
    word_spans = list(re.finditer(r"[a-z]+", searchable))
    words = [normalize_word(word) for word in raw_words]
    ideals, clips = [], []
    seen_paths = set()
    for entry in load_sign_term_entries():
        aliases = [entry["keyword"], *entry["synonyms"].split("|")]
        matched = False
        match_index = -1
        for alias in aliases:
            alias_words = [normalize_word(word) for word in re.findall(r"[a-z]+", alias)]
            if not alias_words:
                continue
            width = len(alias_words)
            raw_alias_words = re.findall(r"[a-z]+", alias)
            for index in range(len(words) - width + 1):
                raw_match = raw_words[index:index + width] == raw_alias_words
                normalized_match = words[index:index + width] == alias_words
                # Do not collapse gerunds into noun aliases (e.g. "planting"
                # must not match the crops mapping's synonym "plants").
                has_unmatched_gerund = any(
                    word.endswith("ing") and word != raw_alias_words[offset]
                    for offset, word in enumerate(raw_words[index:index + width])
                )
                if raw_match or (normalized_match and not has_unmatched_gerund):
                    matched = True
                    # Use character offsets so term positions can be sorted
                    # with event evidence positions in the same sentence.
                    match_index = word_spans[index].start()
                    break
            if matched:
                break
        if not matched or entry["path"] in seen_paths:
            continue
        seen_paths.add(entry["path"])
        ideals.append({
            "concept": entry["keyword"].replace("_", " ").title(),
            "concept_id": entry["keyword"].upper(),
            "type": "term",
            "event_index": None,
            "event_polarity": "unscoped",
            "event_status": "asserted",
            "video_available": True,
            "required_for_sequence": True,
        })
        clips.append({
            "video_concept": entry["keyword"],
            "path": entry["path"],
            "requested_concept_id": entry["keyword"].upper(),
            "fallback": False,
            "event_polarity": "unscoped",
            "event_status": "asserted",
            "_match_index": match_index,
        })
    # In an eventless negative sentence, keep the NOT sign at the end of the
    # lexical fallback sequence so it negates the preceding action.
    if re.search(r"\b(?:not|no|neither|never|cannot|can't|couldn't|wouldn't|shouldn't|mustn't|won't|don't|doesn't|didn't|isn't|aren't|wasn't|weren't|hasn't|haven't|hadn't)\b", str(text).lower()):
        paired = list(zip(ideals, clips))
        paired.sort(key=lambda pair: pair[0]["concept_id"] == "NEGATION")
        ideals = [ideal for ideal, _ in paired]
        clips = [clip for _, clip in paired]
    return ideals, clips


def translate_manual(text: str) -> dict:
    if not str(text or "").strip():
        return {
            "total_sentences": 0,
            "meaning": "",
            "isl_gloss": [],
            "translations": [],
            "complete_video_sequence": [],
            "process_sequence": [],
            "ideal_event_sequence": [],
            "ideal_sign_sequence": [],
            "renderable_sign_sequence": [],
            "missing_sign_concepts": [],
            "sign_fallbacks": [],
            "translation_diagnostics": [],
        }
    sentences = split_sentences(text)
    sentence_detections = detect_process_many(sentences)
    translation_results = []
    complete_video_sequence = []
    ideal_sign_sequence = []
    renderable_sign_sequence = []
    missing_by_id = {}
    fallbacks = []
    diagnostics = []
    all_processes = []
    ideal_event_sequence = []
    global_index = 0
    last_named_agent = ""
    last_signed_agent = ""
    prior_events = []
    paragraph_context_signs = set()
    concept_metadata = load_concept_metadata()
    gloss_resolver = _gloss_resolver()

    for sentence_index, sentence in enumerate(sentences, start=1):
        detection = sentence_detections[sentence_index - 1]
        sentence_events = []
        sentence_videos = []
        sentence_gloss = []
        sentence_ideal_terms = []
        sentence_term_clips = []
        sentence_video_segments = []
        local_to_global = {}
        for process in detection["processes"]:
            event = dict(process["event"])
            local_index = event.get("sequence_index", 1)
            if event.get("sequence_relation") == "after_reference":
                reference_target = next((prior for prior in reversed(prior_events)
                                         if _matches_temporal_reference(event, prior)), None)
                if reference_target is not None:
                    # The phrase refers back to an established event; it is
                    # not a second occurrence to render in the sign sequence.
                    local_to_global[local_index] = reference_target["sequence_index"]
                    continue

            sequence_offset = global_index
            global_index += 1
            event["sequence_index"] = global_index
            ideal_event_sequence.append(event)
            agent = str(event.get("agent", "")).strip()
            if agent.lower() in {"he", "she", "they", "it", "we", "i"} and last_named_agent:
                event["agent"] = last_named_agent
            elif agent and agent.lower() not in {"he", "she", "they", "it", "we", "i"}:
                last_named_agent = agent
            for link in event.get("temporal_links", []):
                # Detector links are sentence-local; translate their target to
                # the page-wide event index.
                local_target = int(link.get("to_sequence_index", local_index))
                if local_target in local_to_global:
                    link["to_sequence_index"] = local_to_global[local_target]
                elif local_target == local_index:
                    if sequence_offset:
                        link["to_sequence_index"] = sequence_offset
                    else:
                        link["to_sequence_index"] = 0
                else:
                    link["to_sequence_index"] = local_target + sequence_offset
            event["temporal_links"] = [link for link in event.get("temporal_links", [])
                                        if link["to_sequence_index"] > 0
                                        and link["to_sequence_index"] != global_index]
            if global_index > 1 and not event.get("temporal_links"):
                event["temporal_links"] = [{"relation": "then", "to_sequence_index": global_index - 1}]
            local_to_global[local_index] = global_index
            prior_events.append(event)

            # Assemble the gloss as context + action concept for this event.
            # The video resolver can still produce all clips, but should not
            # rescan each event's full sentence and repeat the farmer/topic.
            detected_concepts = list(event.get("sign_concepts") or process.get("sign_concepts") or [])
            markers = [concept for concept in detected_concepts
                       if str(concept).upper() in END_MARKERS]
            process_concepts = [concept for concept in detected_concepts
                                if str(concept).upper() not in END_MARKERS]
            process_keys = []
            omit = {sign.lower() for sign in paragraph_context_signs}
            for concept in process_concepts:
                record = concept_metadata.get(str(concept).upper())
                if record:
                    component_keys = [str(sign).lower() for sign in record["sign_concepts"]]
                    process_keys.extend(component_keys)
                    omit.update(component_keys)

            agent_keys = map_words(str(event.get("agent", "")).lower().split(),
                                   gloss_resolver, spot=True)
            agent_key = agent_keys[0] if agent_keys else ""
            if agent_key and agent_key == last_signed_agent:
                omit.add(agent_key)
            elif agent_key:
                last_signed_agent = agent_key

            context = event_context_signs(event, gloss_resolver, omit=omit)
            pre_context = [str(sign).upper() for sign in context["pre"]]
            patient_context = map_words(
                str(event.get("patient", "")).lower().split(), gloss_resolver, spot=True
            )
            for sign in patient_context:
                normalized = str(sign).upper()
                if normalized not in pre_context and normalized.lower() not in paragraph_context_signs:
                    pre_context.append(normalized)
            paragraph_context_signs.update(sign.lower() for sign in pre_context)

            action_key = gloss_resolver.resolve(str(event.get("action", "")), spot=True)
            # A detector may return a method as a process variant (for example,
            # DRIP_IRRIGATION) alongside its parent action. Put that variant
            # before the parent so the video sequence follows the gloss roles.
            variant_id = str(event.get("process_variant_id", "")).strip().upper()
            method_process_concepts = [
                concept for concept in process_concepts
                if str(concept).strip().upper() == variant_id
            ] if variant_id else []
            action_process_concepts = [
                concept for concept in process_concepts
                if str(concept).strip().upper() != variant_id
            ] if variant_id else list(process_concepts)
            ordered_process_concepts = method_process_concepts + action_process_concepts
            ordered_process_keys = []
            for concept in ordered_process_concepts:
                record = concept_metadata.get(str(concept).upper())
                if record:
                    ordered_process_keys.extend(
                        str(sign).lower() for sign in record["sign_concepts"]
                    )
            ordered_process_keys = list(dict.fromkeys(ordered_process_keys))
            process_gloss = [str(sign).upper() for sign in ordered_process_keys]

            method_signs = map_words(
                str(event.get("method", "")).lower().split(), gloss_resolver, spot=True
            )
            method_context = [
                str(sign).upper() for sign in method_signs
                if sign not in ordered_process_keys
                and str(sign).upper() not in pre_context
            ]
            action_context = ([action_key.upper()] if action_key
                              and action_key not in ordered_process_keys else [])

            marker_gloss = {
                "NEGATION": "NOT",
                "CESSATION": "STOP",
                "HYPOTHETICAL": "MAY",
            }
            negation_context = [marker_gloss.get(str(marker).upper(), str(marker).upper())
                                for marker in markers]
            question_context = [str(sign).upper() for sign in context["post"]]
            event_gloss = list(dict.fromkeys(
                pre_context + method_context + process_gloss + action_context
                + negation_context + question_context
            ))

            ordered_concepts = list(dict.fromkeys(
                pre_context + method_context + ordered_process_concepts
                + action_context + markers + question_context
            ))
            event["sign_concepts_detected"] = detected_concepts
            event["sign_concepts"] = ordered_concepts
            # Resolve the same ordered gloss used above. This keeps lexical
            # actor/object/method clips in their sentence positions instead of
            # appending them after all process clips.
            video_concepts = list(ordered_concepts)
            video_event = {**event, "sign_concepts": video_concepts}
            process_for_video = {
                **process,
                "sign_concepts": video_concepts,
                "context_signs_resolved": True,
                "event": video_event,
            }
            video_result = generate_video_sequence(process_for_video)
            sentence_events.append({
                "process_id": event["process_id"],
                "process_name": event["process_name"],
                "category": event["category"],
                "polarity": event.get("polarity", "positive"),
                "status": event.get("status", "asserted"),
                "semantic_confidence": event["semantic_confidence"],
                "bart_verified": event["bart_verified"],
                "bart_score": event["bart_score"],
                "combined_score": event["confidence"],
                "context_verified": process.get("context_verified", True),
                "event": event,
                "video_sequence": video_result["video_sequence"],
                "ideal_sign_sequence": video_result["ideal_sign_sequence"],
                "renderable_sign_sequence": video_result["renderable_sign_sequence"],
                "missing_sign_concepts": video_result["missing_sign_concepts"],
                "fallbacks": video_result["fallbacks"],
                "polarity_rendered": video_result["polarity_rendered"],
                "translation_diagnostics": video_result["translation_diagnostics"],
            })
            all_processes.append(event["process_name"])
            evidence_start = sentence.lower().find(str(event.get("evidence", "")).lower())
            sentence_video_segments.append((max(evidence_start, 0), video_result["video_sequence"]))
            sentence_gloss.extend(event_gloss)
            ideal_sign_sequence.extend(video_result["ideal_sign_sequence"])
            renderable_sign_sequence.extend(video_result["renderable_sign_sequence"])
            fallbacks.extend(video_result["fallbacks"])
            diagnostics.extend(video_result["translation_diagnostics"])
            for missing in video_result["missing_sign_concepts"]:
                item = missing_by_id.get(missing["concept_id"])
                if item is None:
                    item = dict(missing)
                    missing_by_id[missing["concept_id"]] = item
                else:
                    previous = [x.strip() for x in item.get("example_sentence", "").split(" | ")]
                    normalize = lambda value: value.strip().rstrip(".!?").lower()
                    if normalize(sentence) not in {normalize(value) for value in previous}:
                        item["example_sentence"] = (item.get("example_sentence", "") + " | " + sentence).strip(" |")

        # Keep mapped vocabulary available even when process recognition has no
        # confident match. Place any additional lexical clips at the position
        # where their keyword occurs, while event clips stay grouped in their
        # actor/object/action order.
        term_ideals, term_clips = _term_signs(
            sentence, [item["event"] for item in sentence_events]
        )
        seen_paths = {clip["path"] for item in sentence_events
                      for clip in item["renderable_sign_sequence"]}
        for ideal, clip in zip(term_ideals, term_clips):
            if clip["path"] not in seen_paths:
                sentence_ideal_terms.append(ideal)
                match_index = clip.pop("_match_index", 0)
                if ideal["concept_id"] == "NEGATION":
                    match_index = len(sentence) + 1
                sentence_term_clips.append(clip)
                sentence_video_segments.append((match_index, [clip["path"]]))
                sentence_gloss.append(
                    "NOT" if ideal["concept_id"] == "NEGATION" else ideal["concept_id"]
                )
                seen_paths.add(clip["path"])
        if not sentence_events and not sentence_term_clips:
            diagnostics.append({
                "code": "UNMAPPED_TERM",
                "sentence": sentence,
                "message": "No keyword or synonym in the agricultural sign mapping matched this input.",
            })
        sentence_videos = []
        for _, segment in sorted(sentence_video_segments, key=lambda item: item[0]):
            for path in segment:
                if path not in sentence_videos:
                    sentence_videos.append(path)
        if not sentence_events:
            ideal_sign_sequence.extend(sentence_ideal_terms)
        renderable_sign_sequence.extend(sentence_term_clips)
        complete_video_sequence.extend(sentence_videos)
        translation_results.append({
            "sentence": sentence,
            "meaning": sentence.strip(),
            "isl_gloss": sentence_gloss,
            "isl_gloss_text": " ".join(sentence_gloss),
            "sentence_index": sentence_index,
            "processes": sentence_events,
            "events": [item["event"] for item in sentence_events],
            "video_sequence": sentence_videos,
            "ideal_sign_sequence": ([concept for item in sentence_events for concept in item["ideal_sign_sequence"]]
                                    + ([] if sentence_events else sentence_ideal_terms)),
            "renderable_sign_sequence": [clip for item in sentence_events for clip in item["renderable_sign_sequence"]] + sentence_term_clips,
            "missing_sign_concepts": [concept for item in sentence_events for concept in item["missing_sign_concepts"]],
        })

    return {
        "total_sentences": len(sentences),
        "meaning": " ".join(item["meaning"] for item in translation_results),
        "isl_gloss": [token for item in translation_results for token in item["isl_gloss"]],
        "translations": translation_results,
        "complete_video_sequence": complete_video_sequence,
        "process_sequence": all_processes,
        "ideal_event_sequence": ideal_event_sequence,
        "ideal_sign_sequence": ideal_sign_sequence,
        "renderable_sign_sequence": renderable_sign_sequence,
        "missing_sign_concepts": list(missing_by_id.values()),
        "sign_fallbacks": fallbacks,
        "translation_diagnostics": diagnostics,
    }
