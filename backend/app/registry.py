"""Extensible language, voice, template and generation-kind registries."""

LANGUAGES = [
    {"code": "ar", "name": "Arabic", "dialects": ["msa", "egyptian", "gulf", "levantine", "moroccan", "iraqi", "yemeni", "sudanese", "libyan", "tunisian", "algerian"]},
    {"code": "en", "name": "English", "dialects": ["us", "uk", "au", "in"]},
    {"code": "fr", "name": "French", "dialects": ["fr", "ca"]},
    {"code": "es", "name": "Spanish", "dialects": ["es", "mx", "ar"]},
    {"code": "de", "name": "German", "dialects": ["de"]},
    {"code": "tr", "name": "Turkish", "dialects": ["tr"]},
    {"code": "hi", "name": "Hindi", "dialects": ["hi"]},
    {"code": "ur", "name": "Urdu", "dialects": ["ur"]},
    {"code": "id", "name": "Indonesian", "dialects": ["id"]},
    {"code": "zh", "name": "Chinese", "dialects": ["zh-CN", "zh-TW"]},
    {"code": "ja", "name": "Japanese", "dialects": ["ja"]},
    {"code": "ko", "name": "Korean", "dialects": ["ko"]},
    {"code": "pt", "name": "Portuguese", "dialects": ["pt", "br"]},
    {"code": "it", "name": "Italian", "dialects": ["it"]},
    {"code": "ru", "name": "Russian", "dialects": ["ru"]},
    {"code": "nl", "name": "Dutch", "dialects": ["nl"]},
    {"code": "bn", "name": "Bengali", "dialects": ["bn"]},
    {"code": "sw", "name": "Swahili", "dialects": ["sw"]},
]

VOICES = [
    {"id": "mock-neutral", "name": "Mock Neutral", "provider": "mock", "languages": ["*"], "gender": "neutral"},
    {"id": "elevenlabs", "name": "ElevenLabs (configured)", "provider": "elevenlabs", "languages": ["*"], "gender": "varies"},
    {"id": "azure-neural", "name": "Azure Neural (configured)", "provider": "azure", "languages": ["*"], "gender": "varies"},
]

TEMPLATES = [
    {"id": "clean-title", "name": "Clean Title", "description": "Minimal title-card preview", "aspect_ratios": ["16:9", "9:16", "1:1"]},
    {"id": "social-story", "name": "Social Story", "description": "Vertical social-video preview", "aspect_ratios": ["9:16"]},
    {"id": "product-spotlight", "name": "Product Spotlight", "description": "Product-focused preview", "aspect_ratios": ["16:9", "1:1"]},
]

VIDEO_KINDS = [
    "text-to-video", "image-to-video", "avatar-presenter", "explainer", "slideshow", "ad",
    "reel", "educational", "documentary", "animation", "subtitles-dubbing", "music-video",
    "podcast-clip", "social-template", "screen-enhancement", "auto-caption",
    "video-translation", "repurpose",
]
