import re


def normalize_for_matching(text: str) -> str:
    """
    Create a normalized copy for structural matching.

    The original extracted text must always remain unchanged.
    """

    if not text:
        return ""

    normalized = text

    # Join a single capital letter to a following word.
    # P\\nRELIMINARY -> PRELIMINARY
    # W\\nHEREAS -> WHEREAS
    normalized = re.sub(
        r"\b([A-Z])\s*\n\s*([A-Z]{2,})\b",
        r"\1\2",
        normalized,
    )

    # Join two isolated capital letters.
    # N\\nO. -> NO.
    normalized = re.sub(
        r"\b([A-Z])\s*\n\s*([A-Z])(?=[\s.,;:]|$)",
        r"\1\2",
        normalized,
    )

    # Normalize spaces, preserving paragraph breaks.
    normalized = re.sub(r"[ \t]+", " ", normalized)
    normalized = re.sub(r"\n{3,}", "\n\n", normalized)

    normalized = normalized.replace("–", "-")
    normalized = normalized.replace("—", "-")

    # Remove spaces before punctuation.
    normalized = re.sub(r"\s+([.,;:])", r"\1", normalized)

    return normalized.strip()
