"""Shared spaCy pipeline and sentence segmentation for the backend."""

import spacy


nlp = spacy.load("en_core_web_sm")


def split_sentences(text: str) -> list[str]:
    """Split text into sentences using the shared English parser."""
    return [sentence.text.strip() for sentence in nlp(text).sents]
