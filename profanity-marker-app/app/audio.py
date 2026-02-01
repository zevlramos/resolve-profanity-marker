"""Audio extraction using pyav (av package)."""

import os
import tempfile

import av


def extract_segment(source_path, start_sec, end_sec, output_dir=None):
    """
    Extract audio segment from source media file as 16-bit mono 16kHz WAV.

    Args:
        source_path: Path to source media file
        start_sec: Start time in seconds
        end_sec: End time in seconds
        output_dir: Directory for temp file (default: system temp)

    Returns:
        Path to extracted WAV file (caller should clean up)
    """
    if output_dir is None:
        output_dir = tempfile.gettempdir()

    out_path = os.path.join(output_dir, f"profanity_segment_{os.getpid()}.wav")

    container = av.open(source_path)
    audio_stream = container.streams.audio[0]

    # Seek to near start position
    target_pts = int(start_sec / audio_stream.time_base)
    container.seek(target_pts, stream=audio_stream)

    resampler = av.AudioResampler(
        format="s16",
        layout="mono",
        rate=16000
    )

    output = av.open(out_path, "w")
    out_stream = output.add_stream("pcm_s16le", rate=16000)
    out_stream.layout = "mono"

    for frame in container.decode(audio=0):
        timestamp = float(frame.pts * audio_stream.time_base)
        if timestamp > end_sec:
            break
        if timestamp < start_sec - 1.0:
            continue

        resampled = resampler.resample(frame)
        for r_frame in resampled:
            packet = out_stream.encode(r_frame)
            if packet:
                output.mux(packet)

    # Flush encoder
    packet = out_stream.encode(None)
    if packet:
        output.mux(packet)

    output.close()
    container.close()

    return out_path
