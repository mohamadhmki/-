import asyncio

from app.providers import MockTTSProvider, MockVideoProvider


def test_mock_tts_creates_wave_file(tmp_path):
    output = tmp_path / "voice.wav"
    asyncio.run(MockTTSProvider().synthesize("sample", output))
    assert output.read_bytes().startswith(b"RIFF")


def test_video_provider_requires_ffmpeg_or_renders(tmp_path):
    import shutil
    if not shutil.which("ffmpeg"):
        return
    output = tmp_path / "sample.mp4"
    asyncio.run(MockVideoProvider().render("hello from mock", 2, "16:9", output))
    assert output.is_file() and output.stat().st_size > 500
