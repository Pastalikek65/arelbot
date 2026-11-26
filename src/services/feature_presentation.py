"""Shared Telegram rendering for typed feature results.

Commands, scheduled deliveries and callbacks all consume the same
``FeatureResult`` envelope. Keeping this formatter in the feature layer avoids
small presentation differences that can hide stale data or expose an unsafe
source link in one Telegram surface.
"""

from __future__ import annotations

from html import escape
import re
from typing import Any
from urllib.parse import urlsplit

from src.security.output_sanitizer import sanitize_html
from src.services.time_format import format_turkey_datetime


def _safe_source_url(value: Any) -> str:
    candidate = str(value or "").strip()
    if not candidate:
        return ""
    try:
        parsed = urlsplit(candidate)
    except ValueError:
        return ""
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc:
        return ""
    if parsed.username or parsed.password:
        return ""
    return candidate


def format_feature_result(result: Any, fallback: str) -> str:
    """Render a typed result with bounded source and freshness annotations."""

    if not getattr(result, "ok", False):
        return sanitize_html(str(fallback or "Veri alınamadı. Biraz sonra tekrar dene."))

    blocks = getattr(result, "display_blocks", ()) or ()
    content = "\n\n".join(sanitize_html(str(block)) for block in blocks if str(block).strip()) if blocks else "Gösterilecek veri bulunamadı."
    content = re.sub(r'</?a(?:\s+[^>]*)?>', '', content, flags=re.IGNORECASE)
    content = re.sub(r'https?://[^\s<>]+', '', content, flags=re.IGNORECASE)
    annotations: list[str] = []
    metadata = getattr(result, "metadata", {}) or {}
    if getattr(result, "stale", False):
        annotations.append(
            "<i>Kaynak geçici olarak kullanılamadı. Son alınan veri gösteriliyor; güncelliğini kaynaktan kontrol et.</i>"
        )
    elif metadata.get("fresh") is False:
        annotations.append(
            "<i>Bu bilgi beklenenden eski olabilir; güncelliğini kontrol et.</i>"
        )

    fetched_at = getattr(result, "fetched_at", None)
    if fetched_at is not None:
        try:
            fetched = format_turkey_datetime(fetched_at)
        except (AttributeError, TypeError, ValueError):
            fetched = ""
        if fetched:
            annotations.append(f"<i>Veri zamanı: {escape(fetched)}</i>")

    return content + (("\n\n" + "\n".join(annotations)) if annotations else "")
