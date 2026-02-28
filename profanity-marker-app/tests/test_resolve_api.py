"""Tests for app.resolve_api module — uses mock Resolve objects."""

import json
from unittest.mock import MagicMock

from app import resolve_api


class TestGetSubtitleTracks:
    """Tests for resolve_api.get_subtitle_tracks()."""

    def test_returns_tracks(self, mock_timeline):
        """Should return list of (index, name) tuples."""
        tracks = resolve_api.get_subtitle_tracks(mock_timeline)
        assert len(tracks) == 1
        assert tracks[0] == (1, "Subtitle 1")

    def test_no_tracks(self, mock_timeline):
        """Should return empty list when track count is 0."""
        mock_timeline.GetTrackCount.side_effect = None
        mock_timeline.GetTrackCount.return_value = 0
        tracks = resolve_api.get_subtitle_tracks(mock_timeline)
        assert tracks == []

    def test_fallback_name(self, mock_timeline):
        """Should use 'Subtitle N' when track name is empty."""
        mock_timeline.GetTrackName.return_value = ""
        tracks = resolve_api.get_subtitle_tracks(mock_timeline)
        assert tracks[0][1] == "Subtitle 1"


class TestReadSubtitles:
    """Tests for resolve_api.read_subtitles()."""

    def test_reads_subtitle_items(self, mock_timeline):
        """Should return subtitle dicts with start_frame, end_frame, text."""
        subs = resolve_api.read_subtitles(mock_timeline, 1)
        assert len(subs) == 1
        assert subs[0]["text"] == "What the hell is going on"
        assert subs[0]["start_frame"] == 300
        assert subs[0]["end_frame"] == 400

    def test_empty_track(self, mock_timeline):
        """Should return empty list when track has no items."""
        mock_timeline.GetItemListInTrack.side_effect = None
        mock_timeline.GetItemListInTrack.return_value = None
        subs = resolve_api.read_subtitles(mock_timeline, 1)
        assert subs == []

    def test_skips_items_with_no_text(self, mock_timeline):
        """Should skip subtitle items where GetName() returns empty."""
        empty_item = MagicMock()
        empty_item.GetName.return_value = ""
        mock_timeline.GetItemListInTrack.side_effect = None
        mock_timeline.GetItemListInTrack.return_value = [empty_item]
        subs = resolve_api.read_subtitles(mock_timeline, 1)
        assert subs == []


class TestAddMarker:
    """Tests for resolve_api.add_marker()."""

    def test_calls_timeline_add_marker(self, mock_timeline):
        """Should pass all args through to timeline.AddMarker."""
        result = resolve_api.add_marker(mock_timeline, 100, "Red", "test", "note", 1, "{}")
        assert result is True
        mock_timeline.AddMarker.assert_called_once_with(100, "Red", "test", "note", 1, "{}")

    def test_default_duration_and_custom_data(self, mock_timeline):
        """Should use default duration=1 and empty custom_data."""
        resolve_api.add_marker(mock_timeline, 50, "Green", "word", "n")
        mock_timeline.AddMarker.assert_called_once_with(50, "Green", "word", "n", 1, "")


class TestDeleteMarker:
    """Tests for resolve_api.delete_marker()."""

    def test_deletes_at_frame(self, mock_timeline):
        result = resolve_api.delete_marker(mock_timeline, 100)
        assert result is True
        mock_timeline.DeleteMarkerAtFrame.assert_called_once_with(100)


class TestGetTimelineFps:
    """Tests for resolve_api.get_timeline_fps()."""

    def test_returns_float(self, mock_timeline):
        fps = resolve_api.get_timeline_fps(mock_timeline)
        assert fps == 24.0
        assert isinstance(fps, float)


class TestGetTimelineStart:
    """Tests for resolve_api.get_timeline_start()."""

    def test_returns_int(self, mock_timeline):
        start = resolve_api.get_timeline_start(mock_timeline)
        assert start == 0
        assert isinstance(start, int)


class TestAddProfanityMarkers:
    """Tests for resolve_api.add_profanity_markers()."""

    def test_adds_markers_for_detections(self, mock_timeline):
        """Should add red markers and return count."""
        detections = [
            {"word": "hell", "frame": 300, "end_frame": 400, "context": "What the hell"}
        ]
        added = resolve_api.add_profanity_markers(mock_timeline, detections, 0.3)
        assert added == 1
        # Verify it was called with Red color
        call_args = mock_timeline.AddMarker.call_args
        assert call_args[0][1] == "Red"

    def test_groups_same_frame_detections(self, mock_timeline):
        """Multiple words at the same frame should produce one marker."""
        detections = [
            {"word": "hell", "frame": 300, "end_frame": 400, "context": "text"},
            {"word": "damn", "frame": 300, "end_frame": 400, "context": "text"},
        ]
        added = resolve_api.add_profanity_markers(mock_timeline, detections, 0.0)
        assert added == 1  # grouped into one marker

    def test_stores_custom_data_json(self, mock_timeline):
        """Marker customData should contain words, subtitle_range, status."""
        detections = [
            {"word": "hell", "frame": 300, "end_frame": 400, "context": "ctx"}
        ]
        resolve_api.add_profanity_markers(mock_timeline, detections, 0.0)
        call_args = mock_timeline.AddMarker.call_args
        custom_data = json.loads(call_args[0][5])
        assert custom_data["words"] == ["hell"]
        assert custom_data["status"] == "pending"
        assert "subtitle_range" in custom_data

    def test_empty_detections(self, mock_timeline):
        """Should return 0 when no detections provided."""
        added = resolve_api.add_profanity_markers(mock_timeline, [], 0.3)
        assert added == 0

    def test_buffer_shifts_frame_back(self, mock_timeline):
        """Buffer should move marker frame earlier."""
        detections = [
            {"word": "hell", "frame": 300, "end_frame": 400, "context": "ctx"}
        ]
        # buffer_seconds=0.5, fps=24 -> buffer_frames=12
        resolve_api.add_profanity_markers(mock_timeline, detections, 0.5)
        call_args = mock_timeline.AddMarker.call_args
        marker_frame = call_args[0][0]
        assert marker_frame == 300 - 12  # 288


class TestGetPendingMarkers:
    """Tests for resolve_api.get_pending_markers()."""

    def test_finds_pending_red_markers(self, mock_timeline):
        """Should return red markers with status=pending."""
        custom = json.dumps({"words": ["hell"], "status": "pending"})
        mock_timeline.GetMarkers.return_value = {
            100: {"color": "Red", "customData": custom},
            200: {"color": "Green", "customData": json.dumps({"status": "refined"})},
        }
        pending = resolve_api.get_pending_markers(mock_timeline)
        assert len(pending) == 1
        assert pending[0][0] == 100

    def test_ignores_non_red_markers(self, mock_timeline):
        mock_timeline.GetMarkers.return_value = {
            100: {"color": "Green", "customData": json.dumps({"status": "pending"})},
        }
        pending = resolve_api.get_pending_markers(mock_timeline)
        assert len(pending) == 0

    def test_ignores_bad_json(self, mock_timeline):
        """Should skip markers with invalid customData JSON."""
        mock_timeline.GetMarkers.return_value = {
            100: {"color": "Red", "customData": "not json{{{"},
        }
        pending = resolve_api.get_pending_markers(mock_timeline)
        assert len(pending) == 0

    def test_empty_markers(self, mock_timeline):
        mock_timeline.GetMarkers.return_value = {}
        pending = resolve_api.get_pending_markers(mock_timeline)
        assert pending == []


class TestFindTimelineItemAtFrame:
    """Tests for resolve_api.find_timeline_item_at_frame()."""

    def test_finds_item_covering_frame(self, mock_timeline, mock_video_item):
        """Should return the item that spans the given frame."""
        item = resolve_api.find_timeline_item_at_frame(mock_timeline, 500)
        assert item is mock_video_item

    def test_returns_none_when_no_item(self, mock_timeline):
        """Should return None if no item covers the frame."""
        mock_timeline.GetItemListInTrack.side_effect = None
        mock_timeline.GetItemListInTrack.return_value = []
        item = resolve_api.find_timeline_item_at_frame(mock_timeline, 500)
        assert item is None


class TestGetTimelineEnd:
    """Tests for resolve_api.get_timeline_end()."""

    def test_returns_int(self, mock_timeline):
        end = resolve_api.get_timeline_end(mock_timeline)
        assert end == 1000
        assert isinstance(end, int)

    def test_calls_get_end_frame(self, mock_timeline):
        resolve_api.get_timeline_end(mock_timeline)
        mock_timeline.GetEndFrame.assert_called_once()


class TestFramesToTimecode:
    """Tests for resolve_api.frames_to_timecode()."""

    def test_one_hour(self):
        # 86400 frames at 24fps = 01:00:00:00
        assert resolve_api.frames_to_timecode(86400, 24.0) == "01:00:00:00"

    def test_zero_frame(self):
        assert resolve_api.frames_to_timecode(0, 24.0) == "00:00:00:00"

    def test_one_second(self):
        # 24 frames at 24fps = 00:00:01:00
        assert resolve_api.frames_to_timecode(24, 24.0) == "00:00:01:00"

    def test_one_minute(self):
        # 1440 frames at 24fps = 00:01:00:00
        assert resolve_api.frames_to_timecode(1440, 24.0) == "00:01:00:00"

    def test_mixed_value(self):
        # 86400 + 5*24 + 23 = 86543 -> 01:00:05:23
        assert resolve_api.frames_to_timecode(86543, 24.0) == "01:00:05:23"

    def test_30fps(self):
        # 30 frames at 30fps = 00:00:01:00
        assert resolve_api.frames_to_timecode(30, 30.0) == "00:00:01:00"

    def test_zero_fps_guarded(self):
        # Should not raise; returns all zeros when fps rounds to 0
        tc = resolve_api.frames_to_timecode(0, 24.0)
        assert tc == "00:00:00:00"


class TestSeekToFrame:
    """Tests for resolve_api.seek_to_frame()."""

    def test_calls_set_current_timecode(self, mock_timeline):
        resolve_api.seek_to_frame(mock_timeline, 86400, 24.0)
        mock_timeline.SetCurrentTimecode.assert_called_once_with("01:00:00:00")

    def test_returns_true_on_success(self, mock_timeline):
        result = resolve_api.seek_to_frame(mock_timeline, 86400, 24.0)
        assert result is True

    def test_returns_false_on_exception(self, mock_timeline):
        mock_timeline.SetCurrentTimecode.side_effect = RuntimeError("IPC error")
        result = resolve_api.seek_to_frame(mock_timeline, 86400, 24.0)
        assert result is False

    def test_correct_timecode_for_offset_frame(self, mock_timeline):
        resolve_api.seek_to_frame(mock_timeline, 86543, 24.0)
        mock_timeline.SetCurrentTimecode.assert_called_with("01:00:05:23")


class TestGetSourceInfo:
    """Tests for resolve_api.get_source_info()."""

    def test_returns_file_path_and_source_seconds(self, mock_video_item):
        """Should calculate source timing using left offset."""
        # item starts at 0, left_offset=100, timeline_frame=240, fps=24
        result = resolve_api.get_source_info(mock_video_item, 240, 24.0)
        assert result["file_path"] == "C:/media/clip.mov"
        # source_frame = 100 + (240 - 0) = 340, source_seconds = 340/24
        assert result["source_seconds"] == 340 / 24.0

    def test_returns_none_when_no_media_pool_item(self):
        """Should return None if item has no media pool item."""
        item = MagicMock()
        item.GetMediaPoolItem.return_value = None
        result = resolve_api.get_source_info(item, 100, 24.0)
        assert result is None

    def test_returns_none_when_no_file_path(self):
        """Should return None if clip has no file path."""
        item = MagicMock()
        mpi = MagicMock()
        mpi.GetClipProperty.return_value = ""
        item.GetMediaPoolItem.return_value = mpi
        result = resolve_api.get_source_info(item, 100, 24.0)
        assert result is None
