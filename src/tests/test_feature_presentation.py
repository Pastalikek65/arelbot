from datetime import datetime, timezone

from src.features.contracts import FeatureResult, ProviderResponse
from src.services.feature_presentation import format_feature_result


def test_feature_result_presentation_is_safe_and_exposes_freshness_metadata():
    result = FeatureResult.success(
        {"content": "<b>Kur</b>"},
        display_blocks=("<b>Kur</b>",),
        response=ProviderResponse(
            data={"content": "<b>Kur</b>"},
            source="Fixture provider",
            source_url="javascript:alert(1)",
            fetched_at=datetime(2026, 10, 10, 7, 0, tzinfo=timezone.utc),
            stale=True,
            metadata={"fresh": False},
        ),
    )

    rendered = format_feature_result(result, "fallback")

    assert rendered.startswith("<b>Kur</b>")
    assert "Kaynak geçici olarak kullanılamadı" in rendered
    assert "Fixture provider" not in rendered
    assert "javascript:" not in rendered
    assert "Veri zamanı: 10.10.2026 10:00" in rendered


def test_feature_result_presentation_uses_controlled_fallback_for_failure():
    result = FeatureResult.failure("PROVIDER_UNAVAILABLE", "private upstream detail")

    assert format_feature_result(result, "<b>Veri alınamadı.</b>") == "<b>Veri alınamadı.</b>"


def test_presentation_removes_links_without_double_escaping_entities():
    result = FeatureResult.success({}, display_blocks=(
        '<a href="https://example.com">Ali&#x27;nin haberi</a> https://example.com/haber',
    ))
    rendered = format_feature_result(result, "Hata")
    assert "https://" not in rendered and "<a " not in rendered
    assert "Ali'nin haberi" in rendered
    assert "&amp;#" not in rendered
