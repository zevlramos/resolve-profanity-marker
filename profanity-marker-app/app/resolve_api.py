"""DaVinci Resolve API wrapper using DaVinciResolveScript IPC."""

import json
import os
import sys


def _get_resolve_script_path():
    """Get path to DaVinciResolveScript module."""
    if sys.platform == "win32":
        return os.path.join(
            os.environ.get("PROGRAMDATA", ""),
            "Blackmagic Design", "DaVinci Resolve", "Support", "Developer",
            "Scripting", "Modules"
        )
    elif sys.platform == "darwin":
        return "/Library/Application Support/Blackmagic Design/DaVinci Resolve/Developer/Scripting/Modules"
    else:
        return "/opt/resolve/Developer/Scripting/Modules"


def connect():
    """
    Connect to DaVinci Resolve via IPC.

    Returns:
        (resolve, project, timeline) tuple

    Raises:
        RuntimeError if connection fails
    """
    script_path = _get_resolve_script_path()
    if script_path not in sys.path:
        sys.path.append(script_path)

    try:
        import DaVinciResolveScript as dvr
    except ImportError:
        raise RuntimeError(
            f"Could not import DaVinciResolveScript.\n"
            f"Expected at: {script_path}\n"
            f"Make sure DaVinci Resolve is installed."
        )

    resolve = dvr.scriptapp("Resolve")
    if resolve is None:
        raise RuntimeError(
            "Could not connect to DaVinci Resolve.\n"
            "Make sure Resolve is running."
        )

    project = resolve.GetProjectManager().GetCurrentProject()
    if project is None:
        raise RuntimeError("No project is currently open in Resolve.")

    timeline = project.GetCurrentTimeline()
    if timeline is None:
        raise RuntimeError("No timeline is currently open in Resolve.")

    return resolve, project, timeline


def get_subtitle_tracks(timeline):
    """Return list of (index, name) for all subtitle tracks."""
    tracks = []
    count = timeline.GetTrackCount("subtitle")
    for i in range(1, count + 1):
        name = timeline.GetTrackName("subtitle", i)
        tracks.append((i, name or f"Subtitle {i}"))
    return tracks


def read_subtitles(timeline, track_index):
    """Read all subtitles from a track. Returns list of dicts."""
    subtitles = []
    items = timeline.GetItemListInTrack("subtitle", track_index)
    if not items:
        return subtitles
    for item in items:
        text = item.GetName()
        if text:
            subtitles.append({
                "start_frame": item.GetStart(),
                "end_frame": item.GetEnd(),
                "text": text
            })
    return subtitles


def add_marker(timeline, frame, color, name, note, duration=1, custom_data=""):
    """Add a marker to the timeline."""
    return timeline.AddMarker(frame, color, name, note, duration, custom_data)


def delete_marker(timeline, frame):
    """Delete marker at frame."""
    return timeline.DeleteMarkerAtFrame(frame)


def get_markers(timeline):
    """Get all timeline markers."""
    return timeline.GetMarkers()


def get_timeline_fps(timeline):
    """Get timeline frame rate as float."""
    return float(timeline.GetSetting("timelineFrameRate"))


def get_timeline_start(timeline):
    """Get timeline start frame."""
    return int(timeline.GetStartFrame())


def get_timeline_items(timeline, track_type="video", track_index=1):
    """Get items from a timeline track."""
    return timeline.GetItemListInTrack(track_type, track_index) or []


def add_profanity_markers(timeline, detections, buffer_seconds):
    """
    Add red markers for profanity detections.

    Groups detections at the same frame and stores metadata in customData.
    Returns count of markers added.
    """
    fps = get_timeline_fps(timeline)
    buffer_frames = int(buffer_seconds * fps)
    timeline_start = get_timeline_start(timeline)

    frame_groups = {}
    for det in detections:
        frame = max(0, det["frame"] - buffer_frames)
        if frame not in frame_groups:
            frame_groups[frame] = {
                "words": [],
                "context": det.get("context", ""),
                "subtitle_start": det["frame"],
                "subtitle_end": det.get("end_frame", det["frame"] + int(fps * 5))
            }
        frame_groups[frame]["words"].append(det["word"])

    added = 0
    for frame, data in frame_groups.items():
        words = ", ".join(data["words"])
        note = f'Context: "{data["context"]}"'
        custom_data = json.dumps({
            "words": data["words"],
            "subtitle_range": {
                "start_frame": data["subtitle_start"],
                "end_frame": data["subtitle_end"],
                "start_seconds": (data["subtitle_start"] - timeline_start) / fps,
                "end_seconds": (data["subtitle_end"] - timeline_start) / fps
            },
            "status": "pending"
        })
        if add_marker(timeline, frame, "Red", words, note, 1, custom_data):
            added += 1
    return added


def get_pending_markers(timeline):
    """Get red markers with status=pending. Returns list of (frame, marker, custom_data)."""
    markers = get_markers(timeline)
    pending = []
    for frame, marker in markers.items():
        if marker.get("color") == "Red" and marker.get("customData"):
            try:
                cd = json.loads(marker["customData"])
                if cd.get("status") == "pending":
                    pending.append((frame, marker, cd))
            except json.JSONDecodeError:
                pass
    return pending


def find_timeline_item_at_frame(timeline, frame):
    """Find the video timeline item that covers a given frame."""
    video_count = timeline.GetTrackCount("video")
    for track in range(1, video_count + 1):
        items = get_timeline_items(timeline, "video", track)
        for item in items:
            if item.GetStart() <= frame < item.GetEnd():
                return item
    return None


def get_timeline_end(timeline):
    """Get timeline end frame as absolute frame number."""
    return int(timeline.GetEndFrame())


def frames_to_timecode(frame, fps):
    """
    Convert an absolute frame number to HH:MM:SS:FF timecode string.

    frame: absolute frame number (e.g. 86543 for 01:00:05:23 at 24fps)
    fps:   timeline frame rate (float)
    """
    hours   = int(frame // (3600 * fps))
    rem     =     frame  % (3600 * fps)
    minutes = int(rem   // (60   * fps))
    rem     =     rem    % (60   * fps)
    seconds = int(rem   // fps)
    fr      = int(rem    % fps)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}:{fr:02d}"


def seek_to_frame(timeline, frame, fps):
    """
    Move Resolve's playhead to the given absolute frame number.

    Returns True if SetCurrentTimecode succeeded, False otherwise.
    """
    tc = frames_to_timecode(frame, fps)
    try:
        return bool(timeline.SetCurrentTimecode(tc))
    except Exception:
        return False


def get_source_info(item, timeline_frame, fps):
    """
    Get source file path and timing for a timeline item at a given frame.

    Returns dict with file_path and source_seconds, or None.
    """
    mpi = item.GetMediaPoolItem()
    if not mpi:
        return None
    file_path = mpi.GetClipProperty("File Path")
    if not file_path:
        return None
    left_offset = item.GetLeftOffset()
    clip_start = item.GetStart()
    source_frame = left_offset + (timeline_frame - clip_start)
    return {
        "file_path": file_path,
        "source_seconds": source_frame / fps
    }
