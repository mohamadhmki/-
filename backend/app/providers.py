"""Provider contracts and honest local mock implementations."""

import asyncio
import shutil
import subprocess
import wave
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

class ProviderError(RuntimeError):
    pass


class ModerationError(ValueError):
    pass


def moderate_text(text: str) -> None:
    """Block common requests for non-consensual impersonation and explicit wrongdoing."""
    normalized = text.casefold()
    blocked = (
        "make a deepfake", "without their consent", "impersonate ", "explosive device",
        "instructions to make a bomb", "non-consensual intimate",
    )
    if any(term in normalized for term in blocked):
        raise ModerationError("Request rejected by safety moderation policy")


class MockVideoProvider:
    name = "mock"

    async def render(self, prompt: str, duration: int, aspect_ratio: str, output: Path) -> None:
        binary = shutil.which("ffmpeg")
        if not binary:
            raise ProviderError("FFmpeg is required for mock video rendering")
        dimensions = {"16:9": (1280, 720), "9:16": (720, 1280), "1:1": (900, 900)}
        width, height = dimensions[aspect_ratio]
        image = Image.new("RGB", (width, height), (24, 35, 58))
        draw = ImageDraw.Draw(image)
        try:
            font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", max(24, width // 24))
        except OSError:
            font = ImageFont.load_default()
        text = prompt[:180]
        lines, current = [], ""
        for word in text.split():
            trial = f"{current} {word}".strip()
            if draw.textbbox((0, 0), trial, font=font)[2] > width - 100 and current:
                lines.append(current)
                current = word
            else:
                current = trial
        if current:
            lines.append(current)
        line_height = max(40, height // 12)
        y = (height - line_height * len(lines)) // 2
        for line in lines:
            draw.text((50, y), line, font=font, fill=(245, 248, 255))
            y += line_height
        output.parent.mkdir(parents=True, exist_ok=True)
        still = output.with_suffix(".png")
        image.save(still)
        result = await asyncio.to_thread(
            subprocess.run,
            [binary, "-hide_banner", "-loglevel", "error", "-y", "-loop", "1", "-i", str(still),
             "-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
             "-t", str(duration), "-r", "24", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
             "-map", "0:v:0", "-map", "1:a:0", "-c:v", "libx264", "-c:a", "aac", str(output)],
            capture_output=True, text=True, timeout=max(90, duration * 10), check=False,
        )
        still.unlink(missing_ok=True)
        if result.returncode:
            raise ProviderError(f"FFmpeg render failed: {result.stderr[-1000:]}")


class LocalImageProvider:
    name = "local"

    async def render(self, prompt: str, aspect_ratio: str, output: Path) -> None:
        dimensions = {"16:9": (1280, 720), "9:16": (720, 1280), "1:1": (1024, 1024)}
        width, height = dimensions[aspect_ratio]
        seed = sum((index + 1) * ord(char) for index, char in enumerate(prompt))
        palette = [
            ((12, 30, 66), (64, 115, 158)),
            ((35, 20, 60), (154, 90, 180)),
            ((20, 55, 45), (76, 145, 118)),
        ]
        start, end = palette[seed % len(palette)]
        image = Image.new("RGB", (width, height))
        pixels = image.load()
        for y in range(height):
            for x in range(width):
                blend_x = x / max(width - 1, 1)
                blend_y = y / max(height - 1, 1)
                blend = (blend_x * 0.6 + blend_y * 0.4)
                pixels[x, y] = tuple(int(start[i] + (end[i] - start[i]) * blend) for i in range(3))
        draw = ImageDraw.Draw(image)
        try:
            body_font = ImageFont.truetype(
                "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", max(22, width // 30)
            )
        except OSError:
            body_font = ImageFont.load_default()
        words = prompt.strip().split()
        lines, current = [], ""
        for word in words:
            trial = f"{current} {word}".strip()
            if draw.textbbox((0, 0), trial, body_font)[2] > width - 160 and current:
                lines.append(current)
                current = word
            else:
                current = trial
        if current:
            lines.append(current)
        draw.ellipse((width * 0.72, height * 0.08, width * 0.98, height * 0.34),
                     fill=(255, 255, 255, 70))
        y = (height - len(lines) * max(36, height // 20)) // 2
        for line in lines[:8]:
            draw.text((80, y), line, font=body_font, fill=(255, 255, 255),
                      stroke_width=2, stroke_fill=(0, 0, 0, 140))
            y += max(36, height // 20)
        output.parent.mkdir(parents=True, exist_ok=True)
        await asyncio.to_thread(image.save, output, "PNG")


async def edit_video_files(inputs: list[Path], output: Path, operations: list[str],
                           subtitle_text: str | None = None) -> None:
    """Apply supported deterministic FFmpeg edits to existing generated artifacts."""
    supported = {"merge", "grayscale", "normalize", "denoise"}
    unknown = set(operations) - supported
    if unknown:
        raise ProviderError(f"Unsupported edit operation(s): {', '.join(sorted(unknown))}")
    ffmpeg = shutil.which("ffmpeg")
    ffprobe = shutil.which("ffprobe")
    if not ffmpeg or not ffprobe:
        raise ProviderError("FFmpeg and ffprobe are required for editing")
    if not inputs or (len(inputs) > 1 and "merge" not in operations):
        raise ProviderError("Multiple input videos require the merge operation")
    probe = await asyncio.to_thread(
        subprocess.run, [ffprobe, "-v", "error", "-select_streams", "v:0",
                         "-show_entries", "stream=width,height", "-of", "csv=s=x:p=0", str(inputs[0])],
        capture_output=True, text=True, timeout=15, check=False,
    )
    try:
        width, height = (int(value) for value in probe.stdout.strip().split("x"))
    except (ValueError, TypeError) as exc:
        raise ProviderError("Unable to read input video dimensions") from exc
    output.parent.mkdir(parents=True, exist_ok=True)
    command = [ffmpeg, "-hide_banner", "-loglevel", "error", "-y"]
    for path in inputs:
        command.extend(["-i", str(path)])
    filters = []
    if len(inputs) > 1:
        joined = "".join(f"[{index}:v:0]" for index in range(len(inputs)))
        filters.append(f"{joined}concat=n={len(inputs)}:v=1:a=0[base]")
        source = "[base]"
    else:
        source = "[0:v:0]"
    names = []
    for op in ("grayscale", "denoise"):
        if op in operations:
            names.append({"grayscale": "hue=s=0", "denoise": "hqdn3d=1.5:1.5:6:6"}[op])
    if names:
        filters.append(f"{source}{','.join(names)}[filtered]")
        source = "[filtered]"
    if subtitle_text:
        image_path = output.with_suffix(".overlay.png")
        image = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(image)
        try:
            font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", max(20, width // 28))
        except OSError:
            font = ImageFont.load_default()
        lines, current = [], ""
        for word in subtitle_text.split():
            trial = f"{current} {word}".strip()
            if draw.textbbox((0, 0), trial, font=font)[2] > width - 80 and current:
                lines.append(current)
                current = word
            else:
                current = trial
        if current:
            lines.append(current)
        y = height - (len(lines) * max(35, height // 14)) - 40
        for line in lines:
            draw.text((40, y), line, font=font, fill=(255, 255, 255, 255),
                      stroke_width=2, stroke_fill=(0, 0, 0, 230))
            y += max(35, height // 14)
        image.save(image_path)
        command.extend(["-loop", "1", "-i", str(image_path)])
        filters.append(f"{source}[{len(inputs)}:v]overlay=0:0:shortest=1[outv]")
        source = "[outv]"
    if filters:
        command.extend(["-filter_complex", ";".join(filters), "-map", source])
    else:
        command.extend(["-map", "0:v:0"])
    command.extend(["-map", "0:a?"])
    if "normalize" in operations:
        command.extend(["-af", "loudnorm=I=-16:TP=-1.5:LRA=11"])
    command.extend(["-pix_fmt", "yuv420p", "-movflags", "+faststart", "-c:v", "libx264",
                    "-preset", "veryfast", "-c:a", "aac", str(output)])
    try:
        result = await asyncio.to_thread(subprocess.run, command, capture_output=True, text=True,
                                         timeout=300, check=False)
    finally:
        output.with_suffix(".overlay.png").unlink(missing_ok=True)
    if result.returncode:
        raise ProviderError(f"FFmpeg edit failed: {result.stderr[-1000:]}")


class MockTTSProvider:
    name = "mock"

    async def synthesize(self, text: str, output: Path) -> None:
        """Create a valid silent WAV artifact; this is a transport/pipeline mock, not speech."""
        output.parent.mkdir(parents=True, exist_ok=True)
        seconds = min(10, max(1, len(text) // 15))

        def write():
            with wave.open(str(output), "wb") as stream:
                stream.setnchannels(1)
                stream.setsampwidth(2)
                stream.setframerate(16000)
                stream.writeframes(b"\x00\x00" * 16000 * seconds)

        await asyncio.to_thread(write)


def get_video_provider():
    return MockVideoProvider()


def get_image_provider():
    return LocalImageProvider()


def get_tts_provider():
    return MockTTSProvider()
