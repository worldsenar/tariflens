"""TrueType font discovery and registration for ReportLab (UTF-8, umlauts, EUR)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont


@dataclass(frozen=True)
class FontPair:
    """Registered ReportLab font names for regular and bold text."""

    regular: str
    bold: str


_CANDIDATES: tuple[tuple[str, str, str, str], ...] = (
    ("TL_Arial", r"C:\Windows\Fonts\arial.ttf", "TL_ArialBold", r"C:\Windows\Fonts\arialbd.ttf"),
    (
        "TL_Calibri",
        r"C:\Windows\Fonts\calibri.ttf",
        "TL_CalibriBold",
        r"C:\Windows\Fonts\calibrib.ttf",
    ),
    (
        "TL_DejaVu",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "TL_DejaVuBold",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ),
    (
        "TL_DejaVuLocal",
        r"C:\Windows\Fonts\DejaVuSans.ttf",
        "TL_DejaVuLocalBold",
        r"C:\Windows\Fonts\DejaVuSans-Bold.ttf",
    ),
)

_CACHED_FONTS: FontPair | None = None


def ensure_fonts() -> FontPair:
    """Register a UTF-8 TrueType font pair supporting äöüß and €, with Helvetica fallback."""
    global _CACHED_FONTS
    if _CACHED_FONTS is not None:
        return _CACHED_FONTS

    registered = set(pdfmetrics.getRegisteredFontNames())
    for reg_name, reg_path, bold_name, bold_path in _CANDIDATES:
        reg_file = Path(reg_path)
        bold_file = Path(bold_path)
        if reg_file.is_file() and bold_file.is_file():
            if reg_name not in registered:
                pdfmetrics.registerFont(TTFont(reg_name, str(reg_file)))
            if bold_name not in registered:
                pdfmetrics.registerFont(TTFont(bold_name, str(bold_file)))
            _CACHED_FONTS = FontPair(regular=reg_name, bold=bold_name)
            return _CACHED_FONTS

    _CACHED_FONTS = FontPair(regular="Helvetica", bold="Helvetica-Bold")
    return _CACHED_FONTS
