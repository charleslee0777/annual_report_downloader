import json
import time
from pathlib import Path

from annual_report_crawler.source_registry import load_source_registry, reload_source_registry


def test_load_source_registry_refreshes_when_file_mtime_changes(tmp_path: Path) -> None:
    registry_path = tmp_path / "source_registry.json"
    registry_path.write_text(
        json.dumps(
            {
                "AAA": {
                    "company_name": "AAA Corp",
                    "preferred_source_family": "bank_ir",
                    "official_sources": [],
                }
            }
        ),
        encoding="utf-8",
    )

    first = load_source_registry(registry_path)
    assert first["AAA"].company_name == "AAA Corp"

    time.sleep(0.01)
    registry_path.write_text(
        json.dumps(
            {
                "AAA": {
                    "company_name": "AAA Updated",
                    "preferred_source_family": "bank_ir",
                    "official_sources": [],
                }
            }
        ),
        encoding="utf-8",
    )

    second = load_source_registry(registry_path)
    assert second["AAA"].company_name == "AAA Updated"


def test_reload_source_registry_forces_refresh_even_without_prior_lookup(tmp_path: Path) -> None:
    registry_path = tmp_path / "source_registry.json"
    registry_path.write_text(
        json.dumps(
            {
                "BBB": {
                    "company_name": "BBB Corp",
                    "preferred_source_family": "bank_ir",
                    "official_sources": [],
                }
            }
        ),
        encoding="utf-8",
    )

    data = reload_source_registry(registry_path)
    assert data["BBB"].company_name == "BBB Corp"


def test_load_source_registry_infers_source_confidence(tmp_path: Path) -> None:
    registry_path = tmp_path / "source_registry.json"
    registry_path.write_text(
        json.dumps(
            {
                "AAA": {
                    "registry_status": "verified",
                    "official_sources": [],
                },
                "BBB": {
                    "registry_status": "seeded",
                    "official_sources": [
                        {
                            "url": "https://example.com/reports",
                            "source_type": "official_ir",
                            "label": "Reports",
                        }
                    ],
                },
                "CCC": {
                    "registry_status": "seeded",
                    "fallback_sources": [
                        {
                            "url": "https://cdn.example.com/ccc-annual-report-2024.pdf",
                            "source_type": "credible_fallback",
                            "label": "CCC annual report 2024 PDF",
                            "source_year": 2024,
                        }
                    ],
                },
                "DDD": {
                    "registry_status": "seeded",
                    "fallback_sources": [
                        {
                            "url": "https://finance.example.com/DDD/documents",
                            "source_type": "credible_fallback",
                            "label": "DDD documents",
                        }
                    ],
                },
            }
        ),
        encoding="utf-8",
    )

    data = load_source_registry(registry_path)

    assert data["AAA"].source_confidence == "verified"
    assert data["BBB"].source_confidence == "seeded_official"
    assert data["CCC"].source_confidence == "seeded_fallback_pdf"
    assert data["DDD"].source_confidence == "fallback_page_only"


def test_load_source_registry_preserves_explicit_source_confidence(tmp_path: Path) -> None:
    registry_path = tmp_path / "source_registry.json"
    registry_path.write_text(
        json.dumps(
            {
                "AAA": {
                    "registry_status": "seeded",
                    "source_confidence": "manual_reviewed",
                    "listing_start_year": 2026,
                    "official_sources": [],
                }
            }
        ),
        encoding="utf-8",
    )

    data = load_source_registry(registry_path)

    assert data["AAA"].source_confidence == "manual_reviewed"
    assert data["AAA"].listing_start_year == 2026
