"""Shared fixtures for profanity-marker-app tests."""

import json
import os
import sys
from unittest.mock import MagicMock

import pytest

# Add app to import path
APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if APP_DIR not in sys.path:
    sys.path.insert(0, APP_DIR)


@pytest.fixture
def tmp_config_file(tmp_path):
    """Provide a temporary config file path."""
    return str(tmp_path / "config.json")


@pytest.fixture
def sample_config():
    """Provide a sample config dict."""
    return {
        "buffer_seconds": 0.3,
        "remove_words": [],
        "add_words": [],
    }


@pytest.fixture
def sample_subtitles():
    """Provide sample subtitle data matching Resolve's format."""
    return [
        {"start_frame": 100, "end_frame": 200, "text": "Hello world"},
        {"start_frame": 300, "end_frame": 400, "text": "What the hell is going on"},
        {"start_frame": 500, "end_frame": 600, "text": "This is clean text"},
    ]


@pytest.fixture
def sample_transcript():
    """Provide sample VOSK transcript output."""
    return [
        {"word": "what", "start": 0.5, "end": 0.8, "conf": 0.95},
        {"word": "the", "start": 0.9, "end": 1.0, "conf": 0.99},
        {"word": "hell", "start": 1.1, "end": 1.4, "conf": 0.92},
        {"word": "is", "start": 1.5, "end": 1.6, "conf": 0.98},
        {"word": "going", "start": 1.7, "end": 2.0, "conf": 0.90},
        {"word": "on", "start": 2.1, "end": 2.2, "conf": 0.97},
    ]


# -- Mock Resolve objects for resolve_api tests --

@pytest.fixture
def mock_subtitle_item():
    """Mock a single subtitle timeline item."""
    item = MagicMock()
    item.GetStart.return_value = 300
    item.GetEnd.return_value = 400
    item.GetName.return_value = "What the hell is going on"
    return item


@pytest.fixture
def mock_video_item():
    """Mock a video timeline item with source info."""
    item = MagicMock()
    item.GetStart.return_value = 0
    item.GetEnd.return_value = 1000
    item.GetLeftOffset.return_value = 100
    mpi = MagicMock()
    mpi.GetClipProperty.return_value = "C:/media/clip.mov"
    item.GetMediaPoolItem.return_value = mpi
    return item


@pytest.fixture
def mock_timeline(mock_subtitle_item, mock_video_item):
    """Mock a DaVinci Resolve timeline object."""
    timeline = MagicMock()
    timeline.GetName.return_value = "Test Timeline"
    timeline.GetSetting.return_value = "24"
    timeline.GetStartFrame.return_value = 0
    timeline.GetTrackCount.side_effect = lambda t: 1  # 1 track for any type
    timeline.GetTrackName.return_value = "Subtitle 1"
    timeline.GetItemListInTrack.side_effect = lambda t, i: (
        [mock_subtitle_item] if t == "subtitle" else [mock_video_item]
    )
    timeline.GetEndFrame.return_value = 1000
    timeline.GetMarkers.return_value = {}
    timeline.AddMarker.return_value = True
    timeline.DeleteMarkerAtFrame.return_value = True
    timeline.SetCurrentTimecode.return_value = True
    return timeline
