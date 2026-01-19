#!/usr/bin/env python3
"""Quick test of SRT parsing and profanity detection without Resolve."""

import sys
import os

# Add current directory to path to import from resolve_profanity_marker
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from resolve_profanity_marker import parse_srt, detect_profanity, load_profanity_config, initialize_profanity

# Load config and initialize profanity detector
script_dir = os.path.dirname(os.path.abspath(__file__))
config = load_profanity_config(script_dir)
initialize_profanity(config)

# Test the SRT parsing
srt_path = os.path.join(os.path.dirname(__file__), "test_subtitles.srt")

print("=" * 60)
print("Testing SRT Parsing and Profanity Detection")
print("=" * 60)
print(f"\nParsing: {srt_path}\n")

detections = parse_srt(srt_path)

if detections:
    print(f"Found {len(detections)} profanity detection(s):\n")
    for i, det in enumerate(detections, 1):
        print(f"{i}. Word: '{det['word']}'")
        print(f"   Time: {det['start_time']}")
        print(f"   Confidence: {det['confidence']}")
        print(f"   Context: {det['context']}")
        print()
else:
    print("No profanity detected.")

print("=" * 60)
