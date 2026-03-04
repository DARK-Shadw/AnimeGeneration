"""FFmpeg service for video assembly, Ken Burns animation, and scene-aware transitions."""
import asyncio
import os
from pathlib import Path

import logging

logger = logging.getLogger(__name__)


async def run_ffmpeg(cmd: list[str], timeout: float = 120.0) -> str:
    """Run an FFmpeg command and return stdout."""
    proc = await asyncio.create_subprocess_exec(
        "ffmpeg", *cmd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout)
    if proc.returncode != 0:
        err_text = stderr.decode(errors="replace")
        # Skip the long config banner, show the actual error
        lines = err_text.splitlines()
        error_lines = [l for l in lines if not l.startswith("  ") or "Error" in l or "error" in l]
        short = "\n".join(error_lines[-10:]) if error_lines else err_text[-500:]
        raise RuntimeError(f"FFmpeg failed (rc={proc.returncode}): {short}")
    return stdout.decode(errors="replace")


async def get_duration(file_path: str) -> float:
    """Get media file duration in seconds using ffprobe."""
    proc = await asyncio.create_subprocess_exec(
        "ffprobe", "-v", "quiet", "-show_entries", "format=duration",
        "-of", "csv=p=0", file_path,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, _ = await proc.communicate()
    try:
        return float(stdout.decode().strip())
    except ValueError:
        return 0.0


async def rescale_to_landscape(
    input_path: str,
    output_path: str,
    width: int = 1024,
    height: int = 768,
) -> str:
    """Pillarbox video to target landscape dimensions.

    Scales video to fit within width x height while preserving aspect ratio,
    then pads with black bars to reach exact target dimensions.
    """
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "-y", "-i", input_path,
        "-vf", f"scale={width}:{height}:force_original_aspect_ratio=decrease,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:black",
        "-c:v", "libx264", "-preset", "fast", "-crf", "23",
        "-c:a", "copy",
        output_path,
    ]
    await run_ffmpeg(cmd)
    logger.info("Rescaled %s to %dx%d -> %s", input_path, width, height, output_path)
    return output_path


async def mux_audio(
    video_path: str,
    audio_path: str | None,
    output_path: str,
    duration_sec: float | None = None,
    max_slowdown: float = 3.0,
) -> str:
    """Mux an audio track into a video file. Handles duration mismatches.

    - If audio is longer than video: slows video (up to max_slowdown) to match,
      then freezes last frame for any remaining gap.
    - If video is longer than audio: trims video to match audio (-shortest)
    - If no audio provided: adds a silent audio track (needed for uniform concat)
    """
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)

    if audio_path and os.path.exists(audio_path):
        video_dur = await get_duration(video_path)
        audio_dur = await get_duration(audio_path)

        if audio_dur > video_dur + 0.5:
            # Audio is longer — use slow-motion stretch to keep motion throughout.
            # Slow-motion looks cinematic for anime (breathing, particles, etc.)
            slowdown = audio_dur / video_dur
            effective_slow = min(slowdown, max_slowdown)
            stretched_dur = video_dur * effective_slow

            vfilters = []
            # Slow down video by adjusting PTS (presentation timestamps)
            vfilters.append(f"setpts=PTS*{effective_slow:.3f}")

            # If still not enough after max slowdown, freeze last frame
            if audio_dur > stretched_dur + 0.3:
                pad = audio_dur - stretched_dur + 0.1
                vfilters.append(f"tpad=stop_mode=clone:stop_duration={pad:.1f}")

            vfilter_str = ",".join(vfilters)
            cmd = [
                "-y",
                "-i", video_path,
                "-i", audio_path,
                "-filter_complex",
                f"[0:v]{vfilter_str}[v]",
                "-map", "[v]",
                "-map", "1:a",
                "-c:v", "libx264", "-preset", "fast", "-crf", "23",
                "-c:a", "aac", "-b:a", "128k",
                "-shortest",
                output_path,
            ]
            logger.info(
                "Mux: slow-mo %.1fx (%.1fs->%.1fs), pad=%.1fs, audio=%.1fs",
                effective_slow, video_dur, stretched_dur,
                max(0, audio_dur - stretched_dur), audio_dur,
            )
        else:
            # Video is same length or longer — just remux (fast, no re-encode)
            cmd = [
                "-y",
                "-i", video_path,
                "-i", audio_path,
                "-map", "0:v:0",  # video from input 0
                "-map", "1:a:0",  # audio from input 1 (our voice, NOT video's built-in audio)
                "-c:v", "copy",
                "-c:a", "aac", "-b:a", "128k",
                "-shortest",
                output_path,
            ]
    else:
        # No audio — add silent track so all clips have uniform streams for concat
        dur = duration_sec or 5.0
        cmd = [
            "-y",
            "-i", video_path,
            "-f", "lavfi", "-i", f"anullsrc=r=24000:cl=mono",
            "-c:v", "copy",
            "-c:a", "aac", "-b:a", "128k",
            "-t", str(dur),
            output_path,
        ]

    await run_ffmpeg(cmd, timeout=120)
    return output_path


# Ken Burns zoom/pan presets as FFmpeg zoompan parameters
KEN_BURNS_PRESETS = {
    "static": {"z": "1", "x": "iw/2-(iw/zoom/2)", "y": "ih/2-(ih/zoom/2)"},
    "zoom_in_slow": {
        "z": "min(zoom+0.001,1.25)",
        "x": "iw/2-(iw/zoom/2)",
        "y": "ih/2-(ih/zoom/2)",
    },
    "zoom_in_fast": {
        "z": "min(zoom+0.003,1.5)",
        "x": "iw/2-(iw/zoom/2)",
        "y": "ih/2-(ih/zoom/2)",
    },
    "zoom_out": {
        "z": "if(eq(on,1),1.3,max(zoom-0.001,1.0))",
        "x": "iw/2-(iw/zoom/2)",
        "y": "ih/2-(ih/zoom/2)",
    },
    "pan_left": {
        "z": "1.1",
        "x": "iw*0.7/zoom-iw*0.7/zoom*on/(duration)",
        "y": "ih/2-(ih/zoom/2)",
    },
    "pan_right": {
        "z": "1.1",
        "x": "iw*0.3/zoom+iw*0.4/zoom*on/(duration)",
        "y": "ih/2-(ih/zoom/2)",
    },
    "pan_up": {
        "z": "1.1",
        "x": "iw/2-(iw/zoom/2)",
        "y": "ih*0.7/zoom-ih*0.4/zoom*on/(duration)",
    },
    "pan_down": {
        "z": "1.1",
        "x": "iw/2-(iw/zoom/2)",
        "y": "ih*0.3/zoom+ih*0.4/zoom*on/(duration)",
    },
    "dolly_in": {
        "z": "min(zoom+0.002,1.4)",
        "x": "iw/2-(iw/zoom/2)",
        "y": "ih/2-(ih/zoom/2)",
    },
    "tilt": {
        "z": "1.15",
        "x": "iw/2-(iw/zoom/2)",
        "y": "ih*0.6/zoom-ih*0.2/zoom*on/(duration)",
    },
    "shake": {  # Will be handled with overlay, use static base
        "z": "1.05",
        "x": "iw/2-(iw/zoom/2)+random(1)*10-5",
        "y": "ih/2-(ih/zoom/2)+random(1)*10-5",
    },
}


async def animate_shot(
    image_path: str,
    output_path: str,
    duration_sec: float,
    camera_movement: str = "static",
    fps: int = 24,
    width: int = 1024,
    height: int = 768,
    audio_path: str | None = None,
    fade_in: float = 0.0,
    fade_out: float = 0.0,
) -> str:
    """Create an animated video clip from a single image using Ken Burns effect."""
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)

    total_frames = int(duration_sec * fps)
    preset = KEN_BURNS_PRESETS.get(camera_movement, KEN_BURNS_PRESETS["static"])

    # Replace 'duration' placeholder with actual frame count
    z_expr = preset["z"].replace("duration", str(total_frames))
    x_expr = preset["x"].replace("duration", str(total_frames))
    y_expr = preset["y"].replace("duration", str(total_frames))

    # Build video filter chain
    vfilters = [
        f"zoompan=z='{z_expr}':x='{x_expr}':y='{y_expr}'"
        f":d={total_frames}:s={width}x{height}:fps={fps}",
    ]

    # Add video fades
    if fade_in > 0:
        vfilters.append(f"fade=t=in:st=0:d={fade_in}")
    if fade_out > 0:
        fade_start = max(duration_sec - fade_out, 0)
        vfilters.append(f"fade=t=out:st={fade_start}:d={fade_out}")

    vfilters.append("format=yuv420p")
    vfilter_str = ",".join(vfilters)

    # Build audio filter chain for fades
    afilters = []
    if fade_in > 0:
        afilters.append(f"afade=t=in:st=0:d={fade_in}")
    if fade_out > 0:
        fade_start = max(duration_sec - fade_out, 0)
        afilters.append(f"afade=t=out:st={fade_start}:d={fade_out}")

    cmd = ["-y", "-loop", "1", "-i", image_path]

    if audio_path and os.path.exists(audio_path):
        cmd.extend(["-i", audio_path])
        if afilters:
            afilter_str = ",".join(afilters)
            cmd.extend([
                "-filter_complex",
                f"[0:v]{vfilter_str}[v];[1:a]{afilter_str}[a]",
                "-map", "[v]",
                "-map", "[a]",
                "-shortest",
            ])
        else:
            cmd.extend([
                "-filter_complex",
                f"[0:v]{vfilter_str}[v]",
                "-map", "[v]",
                "-map", "1:a",
                "-shortest",
            ])
    else:
        # Add silent audio so all clips have uniform streams for concat
        cmd.extend([
            "-f", "lavfi", "-i", f"anullsrc=r=24000:cl=mono",
            "-filter_complex",
            f"[0:v]{vfilter_str}[v]",
            "-map", "[v]",
            "-map", "1:a",
            "-t", str(duration_sec),
        ])

    cmd.extend([
        "-c:v", "libx264", "-preset", "fast", "-crf", "23",
        "-c:a", "aac", "-b:a", "128k",
        "-r", str(fps),
        output_path,
    ])

    await run_ffmpeg(cmd, timeout=max(duration_sec * 10, 30))
    return output_path


async def concat_clips(
    clip_paths: list[str],
    output_path: str,
    transitions: list[str] | None = None,
) -> str:
    """Concatenate video clips with optional transitions.

    transitions: list of transition types aligned with clip boundaries.
    - "cut": hard cut (default, simple concat)
    - "fade": 1s fade to black between clips
    - "crossfade": 0.5s dissolve between clips
    """
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)

    if not clip_paths:
        raise ValueError("No clips to concatenate")

    if len(clip_paths) == 1:
        # Just copy the single clip
        await run_ffmpeg(["-y", "-i", clip_paths[0], "-c", "copy", output_path])
        return output_path

    # Determine if we need xfade transitions
    has_transitions = transitions and any(t != "cut" for t in transitions)

    if has_transitions and len(clip_paths) <= 20:
        # Use xfade filter for scene-aware transitions
        try:
            return await _concat_with_xfade(clip_paths, output_path, transitions)
        except Exception as e:
            logger.warning("xfade concat failed, falling back to simple concat: %s", e)

    # Simple concat demuxer (fast, reliable)
    return await _concat_simple(clip_paths, output_path)


async def _concat_simple(clip_paths: list[str], output_path: str) -> str:
    """Simple concat via FFmpeg concat demuxer."""
    concat_file = output_path + ".concat.txt"
    with open(concat_file, "w") as f:
        for path in clip_paths:
            abs_path = str(Path(path).resolve()).replace(chr(92), "/")
            f.write(f"file '{abs_path}'\n")

    try:
        await run_ffmpeg([
            "-y", "-f", "concat", "-safe", "0", "-i", concat_file,
            "-c:v", "libx264", "-preset", "fast", "-crf", "23",
            "-c:a", "aac", "-b:a", "128k",
            output_path,
        ], timeout=300)
    finally:
        if os.path.exists(concat_file):
            os.unlink(concat_file)

    return output_path


async def _concat_with_xfade(
    clip_paths: list[str],
    output_path: str,
    transitions: list[str],
) -> str:
    """Concat with xfade transitions between clips at scene boundaries.

    Uses FFmpeg xfade video filter and acrossfade audio filter.
    """
    # Get durations of all clips
    durations = []
    for path in clip_paths:
        dur = await get_duration(path)
        durations.append(dur if dur > 0 else 2.0)

    # Build xfade filter chain
    # xfade works pairwise: each transition merges two adjacent clips
    n = len(clip_paths)

    # Transition settings
    transition_map = {
        "cut": None,  # No xfade
        "fade": ("fade", 1.0),  # 1s fade through black
        "fade_black": ("fade", 1.0),
        "crossfade": ("dissolve", 0.5),  # 0.5s dissolve
    }

    # Ensure transitions list matches clip boundaries
    # transitions[i] is the transition BEFORE clip i (i.e. between clip i-1 and clip i)
    while len(transitions) < n:
        transitions.append("cut")

    # Build inputs
    cmd = ["-y"]
    for path in clip_paths:
        cmd.extend(["-i", path])

    # Build xfade filter chain
    video_filters = []
    audio_filters = []
    cumulative_offset = 0.0
    current_video = "[0:v]"
    current_audio = "[0:a]"

    for i in range(1, n):
        trans = transitions[i] if i < len(transitions) else "cut"
        trans_info = transition_map.get(trans)

        if trans_info is None:
            # Simple concat — no transition
            # Use concat filter for this pair
            next_video = f"[{i}:v]"
            next_audio = f"[{i}:a]"
            out_v = f"[v{i}]"
            out_a = f"[a{i}]"
            video_filters.append(f"{current_video}{next_video}concat=n=2:v=1:a=0{out_v}")
            audio_filters.append(f"{current_audio}{next_audio}concat=n=2:v=0:a=1{out_a}")
            current_video = out_v
            current_audio = out_a
            cumulative_offset += durations[i - 1]
        else:
            xfade_type, duration = trans_info
            offset = cumulative_offset + durations[i - 1] - duration
            offset = max(offset, 0.1)

            next_video = f"[{i}:v]"
            next_audio = f"[{i}:a]"
            out_v = f"[v{i}]"
            out_a = f"[a{i}]"

            video_filters.append(
                f"{current_video}{next_video}xfade=transition={xfade_type}:duration={duration}:offset={offset:.3f}{out_v}"
            )
            audio_filters.append(
                f"{current_audio}{next_audio}acrossfade=d={duration}:c1=tri:c2=tri{out_a}"
            )
            current_video = out_v
            current_audio = out_a
            cumulative_offset = offset

    if not video_filters:
        # No transitions needed, use simple concat
        return await _concat_simple(clip_paths, output_path)

    filter_complex = ";".join(video_filters + audio_filters)
    cmd.extend([
        "-filter_complex", filter_complex,
        "-map", current_video,
        "-map", current_audio,
        "-c:v", "libx264", "-preset", "fast", "-crf", "23",
        "-c:a", "aac", "-b:a", "128k",
        output_path,
    ])

    await run_ffmpeg(cmd, timeout=600)
    return output_path


async def add_subtitles(
    video_path: str,
    subtitle_path: str,
    output_path: str,
) -> str:
    """Burn subtitles into video with improved styling."""
    # FFmpeg subtitle filter needs forward slashes and escaped colons
    escaped_path = subtitle_path.replace("\\", "/")
    escaped_path = escaped_path.replace(":", "\\:")

    sub_style = (
        "FontName=Segoe UI Semibold,FontSize=16,PrimaryColour=&Hffffff,"
        "OutlineColour=&H000000,BackColour=&H80000000,"
        "Outline=2,Shadow=1,MarginV=25,"
        "Alignment=2"
    )
    await run_ffmpeg([
        "-y", "-i", video_path,
        "-vf", f"subtitles={escaped_path}:force_style='{sub_style}'",
        "-c:v", "libx264", "-preset", "fast", "-crf", "23",
        "-c:a", "copy",
        output_path,
    ], timeout=300)
    return output_path


async def mix_background_music(
    video_path: str,
    bgm_path: str,
    output_path: str,
    bgm_volume: float = 0.12,
    fade_in_sec: float = 2.0,
    fade_out_sec: float = 3.0,
) -> str:
    """Mix background music into video at low volume, looping to match duration."""
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)

    # Get video duration to set fade out point
    duration = await get_duration(video_path)
    fade_out_start = max(duration - fade_out_sec, 0)

    # BGM filter: loop, volume, fade in/out
    bgm_filter = (
        f"[1:a]aloop=loop=-1:size=2e+09,atrim=0:{duration},"
        f"volume={bgm_volume},"
        f"afade=t=in:st=0:d={fade_in_sec},"
        f"afade=t=out:st={fade_out_start}:d={fade_out_sec}[bgm];"
        f"[0:a][bgm]amix=inputs=2:duration=first:dropout_transition=2[aout]"
    )

    await run_ffmpeg([
        "-y", "-i", video_path, "-i", bgm_path,
        "-filter_complex", bgm_filter,
        "-map", "0:v", "-map", "[aout]",
        "-c:v", "copy",
        "-c:a", "aac", "-b:a", "128k",
        output_path,
    ], timeout=300)
    return output_path
