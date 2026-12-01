"""Dịch câu truy vấn tiếng Anh sang tiếng Việt cho tìm caption (bật bằng AUTO_TRANSLATE_EN_CAPTION)."""

import logging
import re
from functools import lru_cache

from app.core.config import get_settings

logger = logging.getLogger(__name__)

VI_DIACRITICS = set(
    "àáảãạăằắẳẵặâầấẩẫậđèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵ"
    "ÀÁẢÃẠĂẰẮẲẴẶÂẦẤẨẪẬĐÈÉẺẼẸÊỀẾỂỄỆÌÍỈĨỊÒÓỎÕỌÔỒỐỔỖỘƠỜỚỞỠỢÙÚỦŨỤƯỪỨỬỮỰỲÝỶỸỴ"
)

COMMON_EN_WORDS = {
    "a", "an", "the", "in", "on", "at", "to", "for", "of", "with", "and", "or", "is", "are",
    "was", "were", "by", "from", "as", "into", "through", "during", "before", "after",
    "above", "below", "between", "out", "off", "over", "under", "again", "then", "once",
    "here", "there", "when", "where", "why", "how", "all", "any", "both", "each", "few",
    "more", "most", "other", "some", "such", "no", "nor", "not", "only", "own", "same",
    "so", "than", "too", "very", "can", "will", "just", "should", "now", "person", "man",
    "woman", "people", "group", "car", "cars", "holding", "standing", "walking", "running",
    "wearing", "sitting", "looking", "talking", "speaking", "playing", "driving", "riding",
    "view", "close-up", "closeup", "shot", "scene", "background", "outdoor", "outdoors",
    "indoor", "indoors", "red", "blue", "green", "white", "black", "yellow", "two", "three",
    "one", "four", "five", "several", "front", "behind", "side", "chef", "cutting", "vegetables",
    "dam", "drone", "colliding", "highway", "street", "city", "room", "water", "sky", "sea",
    "beach", "crowd", "stage", "camera", "hand", "hands", "face", "hair", "dog", "cat", "animal",
    "eating", "drinking", "cooking", "jumping", "dancing", "exercising", "toes", "feet", "head",
}  # fmt: skip

COMMON_VI_UNACCENTED = {
    "nguoi", "trong", "dang", "nhom", "mot", "nhung", "co", "tren", "duoi", "va", "cua",
    "cho", "canh", "quay", "chiec", "con", "tai", "vao", "den", "khi", "khong", "thi",
    "nhieu", "it", "ao", "quan", "xe", "nha", "duong", "bien", "troi", "tay", "chan",
    "phat", "bieu", "tap", "duc", "nam", "nu", "dung", "ngoi", "di", "chay", "an", "uong",
}  # fmt: skip

_gemini_client = None


def _get_gemini_client():
    global _gemini_client
    if _gemini_client is None:
        settings = get_settings()
        try:
            from google import genai

            _gemini_client = genai.Client(
                vertexai=True, project=settings.project_id, location=settings.vertex_location
            )
        except Exception as exc:
            logger.warning("Không khởi tạo được Gemini để dịch: %s", exc)
            _gemini_client = False
    return _gemini_client or None


def is_english_query(text: str) -> bool:
    if not text or not isinstance(text, str):
        return False
    if any(c in VI_DIACRITICS for c in text):
        return False
    tokens = set(re.findall(r"\b[a-zA-Z]+\b", text.lower()))
    if not tokens:
        return False
    vi_count = sum(1 for t in tokens if t in COMMON_VI_UNACCENTED)
    en_count = sum(1 for t in tokens if t in COMMON_EN_WORDS)
    if vi_count > en_count:
        return False
    if en_count > 0:
        return True
    return len(tokens) >= 2


@lru_cache(maxsize=2048)
def translate_en_to_vi(text: str) -> str:
    clean = text.strip()
    if not clean:
        return clean

    client = _get_gemini_client()
    if client is not None:
        try:
            from google.genai import types

            prompt = (
                "Translate this English video retrieval search query into natural Vietnamese "
                "for matching video captions. Keep visual terms accurate (e.g. cận cảnh, góc nhìn trên cao). "
                f"Return ONLY the translated Vietnamese text, without any quotes or explanations:\n{clean}"
            )
            response = client.models.generate_content(
                model=get_settings().model_id,
                contents=[prompt],
                config=types.GenerateContentConfig(
                    temperature=0.0,
                    max_output_tokens=100,
                    automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
                ),
            )
            translated = (response.text or "").strip().strip("\"'")
            if translated:
                return translated
        except Exception as exc:
            logger.warning("Gemini dịch lỗi: %s. Thử deep-translator...", exc)

    try:
        from deep_translator import GoogleTranslator

        translated = GoogleTranslator(source="en", target="vi").translate(clean)
        if translated:
            return translated.strip()
    except Exception:
        pass
    return clean


def translate_query_to_vi_if_needed(text: str) -> tuple[str, bool]:
    """(câu dùng để tìm, có dịch hay không)."""
    if is_english_query(text):
        translated = translate_en_to_vi(text)
        if translated and translated != text:
            return translated, True
    return text, False
