"""Profanity detection using better-profanity."""

from better_profanity import profanity


def initialize(config):
    """Initialize profanity detector with custom word lists."""
    profanity.load_censor_words()

    if config.get("remove_words"):
        for word in config["remove_words"]:
            if word in profanity.CENSOR_WORDSET:
                profanity.CENSOR_WORDSET.remove(word)

    if config.get("add_words"):
        profanity.add_censor_words(config["add_words"])


def detect_in_text(text):
    """Return list of unique profanity words found in text."""
    detected = set()
    for word in text.split():
        if profanity.contains_profanity(word):
            detected.add(word)
    return list(detected)


def scan_subtitles(subtitles):
    """
    Scan subtitles for profanity.

    Args:
        subtitles: list of dicts with start_frame, end_frame, text

    Returns:
        list of dicts with word, frame, end_frame, context
    """
    detections = []
    for sub in subtitles:
        words = detect_in_text(sub["text"])
        for word in words:
            detections.append({
                "word": word,
                "frame": sub["start_frame"],
                "end_frame": sub["end_frame"],
                "context": sub["text"][:100]
            })
    return detections
