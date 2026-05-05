# Annual Report Crawler Status

## Overview

This file records completed crawler phases, the current operational baseline, and the next implementation backlog.

Current verified status:

- Test suite: `98 passed`
- Active universe size: `403` tickers
- Active input model: `data/tickers_master.csv` as the operational universe, with `data/tickers.txt` still supported for simple runs
- Registry status: `30 verified`, `373 seeded`, `0 needs_review`
- Priority groups: `p0=59`, `p1=160`, `p2=184`
- Latest-year coverage: `2024 => 398/403` (`98.76%`)
- Remaining unresolved 2024 ticker-years: `3`
- Not-applicable 2024 ticker-years: `2`
- Historical pilot coverage: `2023 => 389/403` (`96.53%`) after Phase 4 round 7 cleanup
- Removed from active universe: `FUCTVGF3`, `FUCTVGF4`, `FUCTVGF5`, `FUCVREIT`

Main metadata and status outputs:

- [data/metadata/reports.csv](data/metadata/reports.csv)
- [data/metadata/crawl_results.csv](data/metadata/crawl_results.csv)
- [data/metadata/coverage_summary.md](data/metadata/coverage_summary.md)
- [data/metadata/unresolved_by_year.csv](data/metadata/unresolved_by_year.csv)
- [data/metadata/registry_seed_status_2024.md](data/metadata/registry_seed_status_2024.md)
- [data/metadata/p1_seed_summary_2024.md](data/metadata/p1_seed_summary_2024.md)
- [data/metadata/p2_seed_summary_2024.md](data/metadata/p2_seed_summary_2024.md)
- [data/metadata/run_state.csv](data/metadata/run_state.csv)
- [data/metadata/restart_manifest.csv](data/metadata/restart_manifest.csv)
- [data/metadata/batch_health_summary.md](data/metadata/batch_health_summary.md)
- [data/metadata/audit_summary.md](data/metadata/audit_summary.md)
- [data/metadata/pilot_2023_summary.md](data/metadata/pilot_2023_summary.md)
- [data/metadata/pilot_2023_phase4_priority.csv](data/metadata/pilot_2023_phase4_priority.csv)
- [data/metadata/pilot_2023_phase4_priority_summary.md](data/metadata/pilot_2023_phase4_priority_summary.md)
- [data/metadata/pilot_2023_round1_summary.md](data/metadata/pilot_2023_round1_summary.md)
- [data/metadata/pilot_2023_round1_phase4_priority.csv](data/metadata/pilot_2023_round1_phase4_priority.csv)
- [data/metadata/pilot_2023_round1_phase4_priority_summary.md](data/metadata/pilot_2023_round1_phase4_priority_summary.md)
- [data/metadata/pilot_2023_round3_summary.md](data/metadata/pilot_2023_round3_summary.md)
- [data/metadata/pilot_2023_round3_phase4_priority.csv](data/metadata/pilot_2023_round3_phase4_priority.csv)
- [data/metadata/pilot_2023_round3_phase4_priority_summary.md](data/metadata/pilot_2023_round3_phase4_priority_summary.md)
- [data/metadata/pilot_2023_round4_summary.md](data/metadata/pilot_2023_round4_summary.md)
- [data/metadata/pilot_2023_round4_phase4_priority.csv](data/metadata/pilot_2023_round4_phase4_priority.csv)
- [data/metadata/pilot_2023_round4_phase4_priority_summary.md](data/metadata/pilot_2023_round4_phase4_priority_summary.md)
- [data/metadata/pilot_2023_round5_summary.md](data/metadata/pilot_2023_round5_summary.md)
- [data/metadata/pilot_2023_round5_phase4_priority.csv](data/metadata/pilot_2023_round5_phase4_priority.csv)
- [data/metadata/pilot_2023_round5_phase4_priority_summary.md](data/metadata/pilot_2023_round5_phase4_priority_summary.md)
- [data/metadata/pilot_2023_round6_summary.md](data/metadata/pilot_2023_round6_summary.md)
- [data/metadata/pilot_2023_round6_phase4_priority.csv](data/metadata/pilot_2023_round6_phase4_priority.csv)
- [data/metadata/pilot_2023_round6_phase4_priority_summary.md](data/metadata/pilot_2023_round6_phase4_priority_summary.md)
- [data/metadata/pilot_2023_round7_summary.md](data/metadata/pilot_2023_round7_summary.md)
- [data/metadata/pilot_2023_round7_phase4_priority.csv](data/metadata/pilot_2023_round7_phase4_priority.csv)
- [data/metadata/pilot_2023_round7_phase4_priority_summary.md](data/metadata/pilot_2023_round7_phase4_priority_summary.md)
- [data/metadata/pilot_2019_2022_summary.md](data/metadata/pilot_2019_2022_summary.md)
- [data/metadata/pilot_2019_2022_priority.csv](data/metadata/pilot_2019_2022_priority.csv)
- [data/metadata/pilot_2019_2022_priority_summary.md](data/metadata/pilot_2019_2022_priority_summary.md)
- [data/metadata/pilot_2019_2022_round1_summary.md](data/metadata/pilot_2019_2022_round1_summary.md)
- [data/metadata/pilot_2019_2022_round1_priority.csv](data/metadata/pilot_2019_2022_round1_priority.csv)
- [data/metadata/pilot_2019_2022_round1_priority_summary.md](data/metadata/pilot_2019_2022_round1_priority_summary.md)
- [data/metadata/pilot_2019_2022_round2_summary.md](data/metadata/pilot_2019_2022_round2_summary.md)
- [data/metadata/pilot_2019_2022_round2_priority.csv](data/metadata/pilot_2019_2022_round2_priority.csv)
- [data/metadata/pilot_2019_2022_round2_priority_summary.md](data/metadata/pilot_2019_2022_round2_priority_summary.md)
- [data/metadata/pilot_2019_2022_round3_summary.md](data/metadata/pilot_2019_2022_round3_summary.md)
- [data/metadata/pilot_2019_2022_round3_priority.csv](data/metadata/pilot_2019_2022_round3_priority.csv)
- [data/metadata/pilot_2019_2022_round3_priority_summary.md](data/metadata/pilot_2019_2022_round3_priority_summary.md)

Current 2024 coverage summary:

- P0: `59/59`
- P1: `158/160`
- P2: `181/184`
- Total: `398/403`

Current unresolved work is concentrated in latest-year source hardening for 3 tickers, plus 2 accepted pre-listing rows, then historical backfill for 2019-2023.

## Phase 1

### Completed

- Removed search-engine HTML scraping as the primary discovery path.
- Added bounded multi-hop discovery across listing pages, detail pages, and direct PDF/document links.
- Expanded candidate and outcome models with source family, crawl depth, year confidence, content type hints, and final URL tracking.
- Added structured ticker-year outcomes to [data/metadata/crawl_results.csv](data/metadata/crawl_results.csv).
- Added request cache, conservative domain throttling, retries, timeout handling, and duplicate detection.
- Kept [data/metadata/reports.csv](data/metadata/reports.csv) as the success-only report metadata output.
- Added thread-safe metadata writing and end-of-run summaries by status, reason, and source family.

### Outcome

Phase 1 made crawler failures observable. Each ticker-year now has a clear outcome record instead of silent failure or ambiguous logs.

## Phase 2

### Completed

- Moved source mapping into [data/source_registry.json](data/source_registry.json).
- Implemented source-family adapters:
  - `bank_ir`
  - `vingroup_ir`
  - `disclosure_attachment`
  - `microsite_annual_report`
  - `static_pdf_cdn`
  - `exchange_disclosure`
  - `credible_public_fallback`
- Added optional Playwright support for JS-required pages, challenge pages, and browser download fallback.
- Added support for exchange/HNX/VNX-style sources and ZIP payload extraction.
- Improved HTML parsing for `data-src`, `data-link`, embedded JSON, `__NEXT_DATA__`, page-context scoring, and asset URL filtering.
- Added alternative official/exchange/public sources for blocked official pages where policy allowed.

### Historical Outcome

Phase 2 is considered complete with an accepted historical baseline of `24/30` on the original Top 30 scope. Later Phase 3 scale-up work superseded this operationally; the current 2024 snapshot is now `398/403`.

## Phase 3

### Completed So Far

1. Master universe and CSV/TXT dual input.

- Added `data/tickers_master.csv` as the operational master universe.
- Kept `data/tickers.txt` as a supported simple input path.
- Added CLI support for:
  - `--tickers-master-file`
  - `--master-priority-group`
  - `--master-registry-status`
  - `--generate-batch-files`

2. Batch execution and resume state.

- Added checkpointing by `ticker/year/source_family/stage` in [data/metadata/run_state.csv](data/metadata/run_state.csv).
- Added CLI controls:
  - `--year-order`
  - `--batch-size`
  - `--batch-index`
  - `--retry-failed`
  - `--max-retries-per-ticker-year`
  - `--stall-hours`
- Added run/restart/health outputs:
  - [data/metadata/run_plan.csv](data/metadata/run_plan.csv)
  - [data/metadata/batch_manifest.csv](data/metadata/batch_manifest.csv)
  - [data/metadata/execution_manifest.csv](data/metadata/execution_manifest.csv)
  - [data/metadata/restart_manifest.csv](data/metadata/restart_manifest.csv)
  - [data/metadata/batch_health.csv](data/metadata/batch_health.csv)

3. Coverage, audit, and reporting.

- Added coverage reports by year, source family, and source type.
- Added unresolved and not-applicable outputs:
  - [data/metadata/unresolved_by_year.csv](data/metadata/unresolved_by_year.csv)
  - [data/metadata/not_applicable_by_year.csv](data/metadata/not_applicable_by_year.csv)
- Added audit reports for duplicates, split reports, stale sources, registry drift, broken sources, and coverage alerts.
- Fixed reporting so `unresolved_by_year.csv` only counts tickers in the current master universe.
- Fixed `not_applicable` semantics to use explicit `source_year_mismatch` / `no_year_aligned_source` outcomes instead of broad registry inference.

4. Download naming standard.

- Standardized downloaded PDFs as:
  - `{ticker}_{year}.pdf`
  - `{ticker}_{year}_2.pdf`
  - `{ticker}_{year}_3.pdf`
- Migrated existing metadata paths to the standard naming format.

5. Registry scale-up for 2024.

- Removed fund/ETF tickers from the active universe.
- Seeded P0 group and reached `59/59` coverage for 2024.
- Seeded P1 group:
  - `160` tickers
  - `106` official IR sources
  - `44` direct fallback PDF sources
  - `10` fallback page sources
  - crawl success `158/160`
- Seeded P2 group:
  - `184` tickers
  - `122` official IR sources
  - `55` direct fallback PDF sources
  - `7` fallback page sources
  - crawl success `181/184`
- Seeded additional verified 2024 direct sources for unresolved tickers where official/exchange/credible public PDFs were found.
- Fixed upload-year parsing so URLs like `/storage/2025/bao-cao-thuong-nien-2024.pdf` are classified by report year `2024`, not upload year `2025`.
- Added `listing_start_year` and classified pre-listing ticker-years as `skipped/pre_listing_year`.
- Seeded NTL 2024 static2 mirror from PHS/Vietstock.
- Current 2024 total: `398/403` covered, `3` unresolved, `2` not applicable.

6. Source confidence classification.

- Added `source_confidence` to the source registry model and loader.
- Preserved explicit registry `source_confidence` values when present.
- Added automatic fallback inference for entries without explicit confidence:
  - `verified`
  - `seeded_official`
  - `seeded_fallback_pdf`
  - `fallback_page_only`
  - `needs_review`
- Exposed `source_confidence` in [data/metadata/master_tickers.csv](data/metadata/master_tickers.csv) and [data/metadata/audit_registry_health.csv](data/metadata/audit_registry_health.csv).
- Current source confidence distribution:
  - `verified=30`
  - `seeded_official=265`
  - `seeded_fallback_pdf=107`
  - `fallback_page_only=1`

7. Historical pilot run for 2023.

- Ran full master-universe pilot for 2023 with `--resume --reload-registry`.
- Output summary: [data/metadata/pilot_2023_summary.md](data/metadata/pilot_2023_summary.md).
- Pilot coverage: `108/403` (`26.8%`).
- Pilot unresolved: `194`.
- Pilot not-applicable: `101`.
- Main finding: the 2024 registry scale-up is not enough for historical backfill; many entries are direct 2024 PDFs and need year-specific 2023 source seeding.
- Highest-impact failure family: `disclosure_attachment` with `161` unresolved rows.

8. Regression coverage.

- Test suite currently passes: `98 passed`.
- Tests cover parser behavior, metadata writers, source registry loading, source adapters, batching, reporting, audit outputs, filename normalization, resume behavior, execution manifests, and restart manifests.

## Phase 4

### Historical Backfill Readiness - 2023 First

Goal: raise 2023 coverage from `108/403` (`26.8%`) to at least `80%` before broad backfill for `2019-2022`.

Phase 4 starts from the 2023 pilot snapshot:

- Coverage: `108/403` (`26.8%`)
- Unresolved: `194`
- Not applicable: `101`
- Top unresolved families:
  - `disclosure_attachment=161`
  - `credible_public_fallback=16`
  - `bank_ir=8`
  - `static_pdf_cdn=8`
- 2024 latest-year baseline remains: `398/403`, unresolved `3`, not-applicable `2`.

### Phase 4 Artifacts

- Pilot summary: [data/metadata/pilot_2023_summary.md](data/metadata/pilot_2023_summary.md)
- Priority queue: [data/metadata/pilot_2023_phase4_priority.csv](data/metadata/pilot_2023_phase4_priority.csv)
- Priority summary: [data/metadata/pilot_2023_phase4_priority_summary.md](data/metadata/pilot_2023_phase4_priority_summary.md)
- Pilot unresolved rows: [data/metadata/pilot_2023_unresolved_by_year.csv](data/metadata/pilot_2023_unresolved_by_year.csv)
- Pilot not-applicable rows: [data/metadata/pilot_2023_not_applicable_by_year.csv](data/metadata/pilot_2023_not_applicable_by_year.csv)
- Round 1 summary: [data/metadata/pilot_2023_round1_summary.md](data/metadata/pilot_2023_round1_summary.md)
- Round 1 priority queue: [data/metadata/pilot_2023_round1_phase4_priority.csv](data/metadata/pilot_2023_round1_phase4_priority.csv)
- Round 1 priority summary: [data/metadata/pilot_2023_round1_phase4_priority_summary.md](data/metadata/pilot_2023_round1_phase4_priority_summary.md)
- Round 3 summary: [data/metadata/pilot_2023_round3_summary.md](data/metadata/pilot_2023_round3_summary.md)
- Round 3 priority queue: [data/metadata/pilot_2023_round3_phase4_priority.csv](data/metadata/pilot_2023_round3_phase4_priority.csv)
- Round 3 priority summary: [data/metadata/pilot_2023_round3_phase4_priority_summary.md](data/metadata/pilot_2023_round3_phase4_priority_summary.md)
- Round 4 summary: [data/metadata/pilot_2023_round4_summary.md](data/metadata/pilot_2023_round4_summary.md)
- Round 4 priority queue: [data/metadata/pilot_2023_round4_phase4_priority.csv](data/metadata/pilot_2023_round4_phase4_priority.csv)
- Round 4 priority summary: [data/metadata/pilot_2023_round4_phase4_priority_summary.md](data/metadata/pilot_2023_round4_phase4_priority_summary.md)
- Round 5 summary: [data/metadata/pilot_2023_round5_summary.md](data/metadata/pilot_2023_round5_summary.md)
- Round 5 priority queue: [data/metadata/pilot_2023_round5_phase4_priority.csv](data/metadata/pilot_2023_round5_phase4_priority.csv)
- Round 5 priority summary: [data/metadata/pilot_2023_round5_phase4_priority_summary.md](data/metadata/pilot_2023_round5_phase4_priority_summary.md)
- Round 6 summary: [data/metadata/pilot_2023_round6_summary.md](data/metadata/pilot_2023_round6_summary.md)
- Round 6 priority queue: [data/metadata/pilot_2023_round6_phase4_priority.csv](data/metadata/pilot_2023_round6_phase4_priority.csv)
- Round 6 priority summary: [data/metadata/pilot_2023_round6_phase4_priority_summary.md](data/metadata/pilot_2023_round6_phase4_priority_summary.md)
- Round 7 summary: [data/metadata/pilot_2023_round7_summary.md](data/metadata/pilot_2023_round7_summary.md)
- Round 7 priority queue: [data/metadata/pilot_2023_round7_phase4_priority.csv](data/metadata/pilot_2023_round7_phase4_priority.csv)
- Round 7 priority summary: [data/metadata/pilot_2023_round7_phase4_priority_summary.md](data/metadata/pilot_2023_round7_phase4_priority_summary.md)

### Phase 4 Round 1 - Historical Source Seeding

Completed Phase 4 step 1 for the highest-confidence historical direct PDF bucket.

- Candidate set: `115` ticker-year rows from `historical_year_source_seed` and `historical_direct_pdf_seed`.
- Valid year-aligned 2023 PDFs found: `98`.
- Seeded registry entries: `98` direct PDF sources with `source_year=2023`.
- Targeted crawl result: `98/98` successful downloads.
- 2023 coverage improved from `108/403` (`26.8%`) to `206/403` (`51.12%`).
- 2023 unresolved reduced from `194` to `185`.
- 2023 not-applicable reduced from `101` to `12`.
- 2024 regression check remains `398/403` (`98.76%`).
- Test suite remains `92 passed`.

### Phase 4 Rounds 2-3 - Disclosure Repair

Completed the main `disclosure_source_repair` and `disclosure_detail_hardening` batch for 2023.

- Starting disclosure backlog after round 1: `161` rows.
- Checked year-aligned 2023 direct PDF mirrors for all remaining disclosure rows.
- Valid full PDF sources found and seeded: `140`.
- Targeted disclosure crawl result: `140/140` successful downloads.
- Additional official 2023 source repaired: `BVH`.
- BVH targeted crawl result: `1/1` successful download.
- 2023 coverage improved from `206/403` (`51.12%`) to `347/403` (`86.1%`).
- 2023 unresolved reduced from `185` to `44`.
- 2023 not-applicable remains `12`.
- 2024 regression check remains `398/403` (`98.76%`).
- Test suite remains `92 passed`.
- Phase 4 2023 target `>=80%` is now met.

### Phase 4 Round 4 - Parser And Detail-Flow Hardening

Processed the remaining `20` disclosure rows with deeper parser/detail-flow fixes.

- Added extraction for bare PDF URLs embedded in scripts, inline JSON, or text fragments.
- Added annual-report recognition for `BCTN`, `AR2023`, and `AR 2023` filename patterns.
- Preserved upload-year handling by preferring filename report year over upload/category year when they conflict.
- Allowed disclosure nested discovery across trusted same-site subdomains.
- Added parser candidate dedupe after combining DOM and regex extraction.
- Kept `corporate profile` / `company profile` excluded to avoid false positives.
- Newly resolved disclosure rows: `DIG`, `MCH`, `IMP`.
- 2023 coverage improved from `347/403` (`86.1%`) to `350/403` (`86.85%`).
- 2023 unresolved reduced from `44` to `41`.
- 2024 regression check remains `398/403` (`98.76%`).
- Test suite now passes: `97 passed`.

### Phase 4 Round 5 - Verified Source Mapping

Processed remaining 2023 unresolved rows with verified direct source mapping and domain-specific source additions.

- Seeded `25` additional year-aligned sources since round 4:
  - `7` official/direct attachment sources from the prior verified batch: `DGW`, `DSE`, `KSB`, `POW`, `SAB`, `TCX`, `TSA`.
  - `6` bank official/direct sources: `HDB`, `KLB`, `MSB`, `OCB`, `SSB`, `VPB`.
  - `1` official static PDF source: `SSC`.
  - `11` credible public fallback sources: `ACB`, `ANT`, `BMC`, `DSC`, `EIB`, `GHC`, `KBC`, `NTC`, `PDV`, `SBA`, `VVS`.
- Targeted crawl result for the round: `25/25` successful downloads across three small batches.
- 2023 coverage improved from `350/403` (`86.85%`) to `375/403` (`93.05%`).
- 2023 unresolved reduced from `41` to `16`.
- 2023 not-applicable remains `12`.
- Remaining unresolved tickers: `AFX`, `CIG`, `CRV`, `DAT`, `GAS`, `GEG`, `LPB`, `NTL`, `ORS`, `SCR`, `SVC`, `TBC`, `TDC`, `VCK`, `VPL`, `VPX`.
- Sources intentionally not seeded: `LPB` current API returns 2024 content; `GAS` available candidate is a two-page disclosure/link document; `CIG` public candidate is marked as shortened; `VVS` official URL returned 404, so the accepted source is the validated Vietstock mirror.
- 2024 regression check remains `398/403` (`98.76%`).
- Test suite remains `97 passed`.

### Phase 4 Round 6 - Remaining Source Mapping And Pre-Listing Classification

Processed the `16` remaining 2023 unresolved rows with verified direct PDFs where available, plus explicit pre-listing classification where the ticker was not yet active in 2023.

- Seeded `7` additional 2023 year-aligned sources:
  - `5` credible public fallback PDFs from `rs.nguoiquansat.vn`: `AFX`, `GAS`, `GEG`, `LPB`, `NTL`.
  - `2` official/static PDF sources: `TBC`, `VCK`.
- Classified `2` rows as pre-listing/not-applicable:
  - `CRV`: HOSE listing/trading starts in 2025.
  - `VPL`: HOSE re-listing/trading starts in 2025.
- Targeted crawl result: `7/7` successful downloads; `2/2` pre-listing skips recorded.
- 2023 coverage improved from `375/403` (`93.05%`) to `382/403` (`94.79%`).
- 2023 unresolved reduced from `16` to `7`.
- 2023 not-applicable increased from `12` to `14` due to explicit `CRV` and `VPL` pre-listing classification.
- Remaining unresolved tickers: `CIG`, `DAT`, `ORS`, `SCR`, `SVC`, `TDC`, `VPX`.
- Sources intentionally not seeded:
  - `CIG`: public candidate is shortened/uncertain, not verified as a full annual report.
  - `DAT`: available 2023 mirror is a one-page link/disclosure PDF.
  - `SVC`: available 2023 candidate is a two-page link announcement.
  - `TDC`: available 2023 candidate is a one-page disclosure/link PDF.
  - `SCR`, `ORS`, `VPX`: no verified full annual-report PDF found yet.
- 2024 regression check remains `398/403` (`98.76%`).
- Test suite remains `97 passed`.

### Phase 4 Round 7 - Final 2023 Cleanup

Processed the remaining 2023 backlog into two buckets: verified source seeding and explicit non-seeded cases where only link-disclosure or unverified documents were found.

- Seeded `8` additional 2023 year-aligned ticker sources:
  - `3` official/static PDF sources: `CCC`, `PNJ`, `LHG`.
  - `5` credible public fallback sources: `BSR`, `GEE`, `LHG`, `PTB`, `VTP`.
- Added split-report handling for direct PDF candidates marked `P1/P2` or `part 1/part 2`, so split annual reports can save multiple PDF records instead of stopping at the first file.
- Reprocessed `LHG` as a split report and stored both parts:
  - `LHG_2023.pdf`
  - `LHG_2023_2.pdf`
- Targeted crawl result: `7/7` ticker-years successful; `LHG` completed as `split_success`.
- 2023 coverage improved from `382/403` (`94.79%`) to `389/403` (`96.53%`).
- 2023 unresolved remains `7`, all with explicit source-family and reason codes.
- 2023 not-applicable reduced from `14` to `7`; remaining source gaps are `CHP`, `DXG`, `PGD` plus accepted pre-listing rows `CRV`, `GEL`, `HPA`, `VPL`.
- Remaining unresolved tickers: `CIG`, `DAT`, `ORS`, `SCR`, `SVC`, `TDC`, `VPX`.
- Sources intentionally not seeded:
  - `CIG`: public candidate remains shortened/uncertain.
  - `DAT`, `TDC`: available 2023 mirrors are one-page disclosure/link PDFs.
  - `CHP`, `DXG`, `PGD`, `PNJ` PHS/Vietstock announcement links that are one-page disclosure PDFs were rejected; `PNJ` was resolved from the official PNJ CDN instead.
  - `SVC`: available 2023 candidate is a two-page link announcement.
  - `SCR`, `ORS`, `VPX`: no verified full annual-report PDF found yet.
- 2024 regression check remains `398/403` (`98.76%`).
- Test suite now passes: `98 passed`.

### Phase 4 Priority Buckets

Initial Phase 4 priority queue:

- `disclosure_source_repair`: `103`
- `historical_year_source_seed`: `99`
- `disclosure_detail_hardening`: `58`
- `historical_direct_pdf_seed`: `16`
- `bank_ir_historical_hardening`: `8`
- `credible_historical_source_search`: `8`
- `accepted_not_applicable`: `2`
- `manual_review`: `1`

Round 1 remaining priority queue:

- `disclosure_source_repair`: `103`
- `disclosure_detail_hardening`: `58`
- `historical_year_source_seed`: `10`
- `bank_ir_historical_hardening`: `8`
- `credible_historical_source_search`: `8`
- `historical_direct_pdf_seed`: `7`
- `accepted_not_applicable`: `2`
- `manual_review`: `1`

Round 3 remaining priority queue:

- `disclosure_source_repair`: `12`
- `historical_year_source_seed`: `10`
- `bank_ir_historical_hardening`: `8`
- `credible_historical_source_search`: `8`
- `disclosure_detail_hardening`: `8`
- `historical_direct_pdf_seed`: `7`
- `accepted_not_applicable`: `2`
- `manual_review`: `1`

Round 4 remaining priority queue:

- `disclosure_source_repair`: `12`
- `historical_year_source_seed`: `10`
- `credible_historical_source_search`: `9`
- `bank_ir_historical_hardening`: `8`
- `historical_direct_pdf_seed`: `7`
- `disclosure_detail_hardening`: `4`
- `accepted_not_applicable`: `2`
- `manual_review`: `1`

Round 5 remaining priority queue:

- `historical_year_source_seed`: `10`
- `disclosure_source_repair`: `6`
- `credible_historical_source_search`: `5`
- `historical_direct_pdf_seed`: `3`
- `accepted_not_applicable`: `2`
- `disclosure_detail_hardening`: `1`
- `manual_review`: `1`

Round 6 remaining priority queue:

- `historical_year_source_seed`: `10`
- `accepted_not_applicable`: `4`
- `credible_historical_source_search`: `3`
- `disclosure_source_repair`: `3`
- `disclosure_detail_hardening`: `1`

Round 7 remaining priority queue:

- `accepted_not_applicable`: `4`
- `credible_historical_source_search`: `3`
- `disclosure_source_repair`: `3`
- `historical_year_source_seed`: `3`
- `disclosure_detail_hardening`: `1`

### Phase 4 Backlog

1. Historical registry seeding for 2023.

- Start with rows that only have 2024 direct PDFs or fallback mirrors.
- Seed only full annual-report PDFs with `source_year=2023`.
- Keep `no_year_aligned_source` for rows where no 2023 source is available.

2. Harden `disclosure_attachment` for historical pages.

- Focus first on `no_candidate_succeeded/disclosure_attachment` and `landing_page_only`.
- Improve nested detail-page to PDF discovery without accepting link-disclosure PDFs.
- Add trusted CDN domains only when they are clearly linked from official company pages.

3. Bank IR historical fixes.

- Focus on bank annual-report archive/detail pages that currently stop at landing pages.
- Preserve existing validation against corporate profiles and financial statements.

4. Pilot rerun loops.

- Run unresolved-only 2023 after each batch.
- Save every round as separate `pilot_2023_roundN_*` files.
- After reaching `>=80%`, rerun 2023 report-only and then 2024 report-only to confirm no regression.

### Phase 4 Definition Of Done

- 2023 coverage is at least `80%`.
- Remaining 2023 failures have clear reason codes and source-family grouping.
- 2024 report-only baseline remains `398/403` or improves.
- `reports.csv` contains only validated full annual reports.
- No aggressive bypass of robots, paywalls, authentication, or anti-bot protections.

## Phase 5

### Representative Historical Pilot - 2019-2022

Goal: measure historical backfill behavior before running the full `403`-ticker universe for `2019-2022`.

Pilot scope:

- Input file: [data/metadata/pilot_2019_2022_representative_tickers.txt](data/metadata/pilot_2019_2022_representative_tickers.txt)
- Tickers: `68`
- Ticker-years: `272`
- Years: `2019-2022`
- Source families represented:
  - `bank_ir`
  - `static_pdf_cdn`
  - `microsite_annual_report`
  - `vingroup_ir`
  - `disclosure_attachment`
  - `credible_public_fallback`
- Included hard cases from 2023 cleanup: `CIG`, `DAT`, `ORS`, `SCR`, `SVC`, `TDC`, `VPX`, `CHP`, `DXG`, `PGD`.

### Phase 5 Artifacts

- Pilot ticker file: [data/metadata/pilot_2019_2022_representative_tickers.txt](data/metadata/pilot_2019_2022_representative_tickers.txt)
- Pilot scoped master: [data/metadata/pilot_2019_2022_master_tickers.csv](data/metadata/pilot_2019_2022_master_tickers.csv)
- Pilot summary: [data/metadata/pilot_2019_2022_summary.md](data/metadata/pilot_2019_2022_summary.md)
- Coverage by year: [data/metadata/pilot_2019_2022_coverage_by_year.csv](data/metadata/pilot_2019_2022_coverage_by_year.csv)
- Coverage by source family: [data/metadata/pilot_2019_2022_coverage_by_source_family.csv](data/metadata/pilot_2019_2022_coverage_by_source_family.csv)
- Coverage by source type: [data/metadata/pilot_2019_2022_coverage_by_source_type.csv](data/metadata/pilot_2019_2022_coverage_by_source_type.csv)
- Unresolved rows: [data/metadata/pilot_2019_2022_unresolved_by_year.csv](data/metadata/pilot_2019_2022_unresolved_by_year.csv)
- Not-applicable rows: [data/metadata/pilot_2019_2022_not_applicable_by_year.csv](data/metadata/pilot_2019_2022_not_applicable_by_year.csv)
- Priority queue: [data/metadata/pilot_2019_2022_priority.csv](data/metadata/pilot_2019_2022_priority.csv)
- Priority summary: [data/metadata/pilot_2019_2022_priority_summary.md](data/metadata/pilot_2019_2022_priority_summary.md)
- Round 1 probe: [data/metadata/pilot_2019_2022_round1_probe.csv](data/metadata/pilot_2019_2022_round1_probe.csv)
- Round 1 seeded sources: [data/metadata/pilot_2019_2022_round1_seeded_sources.csv](data/metadata/pilot_2019_2022_round1_seeded_sources.csv)
- Round 1 seeded tickers: [data/metadata/pilot_2019_2022_round1_seeded_tickers.txt](data/metadata/pilot_2019_2022_round1_seeded_tickers.txt)
- Round 1 summary: [data/metadata/pilot_2019_2022_round1_summary.md](data/metadata/pilot_2019_2022_round1_summary.md)
- Round 1 coverage by year: [data/metadata/pilot_2019_2022_round1_coverage_by_year.csv](data/metadata/pilot_2019_2022_round1_coverage_by_year.csv)
- Round 1 coverage by source family: [data/metadata/pilot_2019_2022_round1_coverage_by_source_family.csv](data/metadata/pilot_2019_2022_round1_coverage_by_source_family.csv)
- Round 1 unresolved rows: [data/metadata/pilot_2019_2022_round1_unresolved_by_year.csv](data/metadata/pilot_2019_2022_round1_unresolved_by_year.csv)
- Round 1 not-applicable rows: [data/metadata/pilot_2019_2022_round1_not_applicable_by_year.csv](data/metadata/pilot_2019_2022_round1_not_applicable_by_year.csv)
- Round 1 priority queue: [data/metadata/pilot_2019_2022_round1_priority.csv](data/metadata/pilot_2019_2022_round1_priority.csv)
- Round 1 priority summary: [data/metadata/pilot_2019_2022_round1_priority_summary.md](data/metadata/pilot_2019_2022_round1_priority_summary.md)
- Round 2 bank probe: [data/metadata/pilot_2019_2022_round2_bank_probe.csv](data/metadata/pilot_2019_2022_round2_bank_probe.csv)
- Round 2 seeded bank sources: [data/metadata/pilot_2019_2022_round2_bank_seeded_sources.csv](data/metadata/pilot_2019_2022_round2_bank_seeded_sources.csv)
- Round 2 summary: [data/metadata/pilot_2019_2022_round2_summary.md](data/metadata/pilot_2019_2022_round2_summary.md)
- Round 2 priority queue: [data/metadata/pilot_2019_2022_round2_priority.csv](data/metadata/pilot_2019_2022_round2_priority.csv)
- Round 2 priority summary: [data/metadata/pilot_2019_2022_round2_priority_summary.md](data/metadata/pilot_2019_2022_round2_priority_summary.md)
- Round 3 disclosure probe: [data/metadata/pilot_2019_2022_round3_disclosure_probe.csv](data/metadata/pilot_2019_2022_round3_disclosure_probe.csv)
- Round 3 seeded disclosure sources: [data/metadata/pilot_2019_2022_round3_disclosure_seeded_sources.csv](data/metadata/pilot_2019_2022_round3_disclosure_seeded_sources.csv)
- Round 3 summary: [data/metadata/pilot_2019_2022_round3_summary.md](data/metadata/pilot_2019_2022_round3_summary.md)
- Round 3 priority queue: [data/metadata/pilot_2019_2022_round3_priority.csv](data/metadata/pilot_2019_2022_round3_priority.csv)
- Round 3 priority summary: [data/metadata/pilot_2019_2022_round3_priority_summary.md](data/metadata/pilot_2019_2022_round3_priority_summary.md)

### Phase 5 Pilot Outcome

- Pilot coverage by year:
  - `2019`: `17/68` (`25.0%`)
  - `2020`: `19/68` (`27.94%`)
  - `2021`: `18/68` (`26.47%`)
  - `2022`: `19/68` (`27.94%`)
- Total covered ticker-years: `73`.
- Unresolved ticker-years: `143`.
- Not-applicable ticker-years: `56`.
- Priority rows: `199`.
- Main action buckets:
  - `historical_year_source_seed`: `56`
  - `historical_direct_pdf_seed`: `46`
  - `disclosure_source_repair`: `35`
  - `bank_ir_historical_hardening`: `32`
  - `disclosure_detail_hardening`: `16`
  - `credible_historical_source_search`: `14`
- Main finding: registry sources seeded for 2023/2024 do not generalize far enough to `2019-2022`; full-universe backfill should not start before historical source seeding and bank/disclosure hardening.
- Runtime note: the long crawl hit the shell timeout after all `272` ticker-years had written crawl outcomes. The pilot is complete for analysis, but future long runs should use smaller batch files or lower-risk source-family batches.
- Regression checks:
  - 2023 remains `389/403` (`96.53%`).
  - 2024 remains `398/403` (`98.76%`).
  - Test suite remains `98 passed`.

### Phase 5 Next Milestone

Work the pilot priority queue before expanding to the full universe.

- First: seed historical direct PDFs for `historical_year_source_seed` and `historical_direct_pdf_seed`.
- Second: harden `bank_ir` archives for banks with landing-page-only failures.
- Third: repair `disclosure_attachment` entrypoints and nested detail flow.
- Fourth: rerun the same pilot and compare coverage before deciding whether to run all `403` tickers for `2019-2022`.

### Phase 5 Round 1 - Historical Direct Source Seeding

Completed the first source-seeding pass for the highest-ROI historical direct PDF buckets.

- Target buckets:
  - `historical_year_source_seed`
  - `historical_direct_pdf_seed`
- Candidate tickers checked: `26`.
- Valid full PDF sources found by probe: `116`.
- Best year-aligned source entries seeded into registry: `78`.
- Targeted crawl scope: `26` tickers x `4` years = `104` ticker-years.
- Targeted crawl result:
  - `78` new successful downloads.
  - `1` duplicate success.
  - `16` `no_year_aligned_source`.
  - `7` `no_candidate`.
  - `2` `no_candidate_succeeded`.
- Pilot coverage by year after Round 1:
  - `2019`: `32/68` (`47.06%`)
  - `2020`: `38/68` (`55.88%`)
  - `2021`: `40/68` (`58.82%`)
  - `2022`: `40/68` (`58.82%`)
- Pilot covered ticker-years improved from `73` to `150`.
- Pilot unresolved ticker-years reduced from `143` to `106`.
- Pilot not-applicable ticker-years reduced from `56` to `16`.
- Remaining priority rows: `122`.
- Remaining top action buckets:
  - `disclosure_source_repair`: `35`
  - `bank_ir_historical_hardening`: `32`
  - `historical_year_source_seed`: `16`
  - `disclosure_detail_hardening`: `16`
  - `credible_historical_source_search`: `14`
  - `historical_direct_pdf_seed`: `9`
- 2023 regression check remains `389/403` (`96.53%`).
- 2024 regression check remains `398/403` (`98.76%`).
- Test suite remains `98 passed`.

### Phase 5 Round 2 - Bank IR Historical Hardening

Completed the bank IR historical hardening pass before disclosure repair.

- Target bank tickers: `ACB`, `EIB`, `HDB`, `KLB`, `MSB`, `OCB`, `SSB`, `VPB`.
- Valid full PDF sources found by probe: `31`.
- Best year-aligned source entries seeded into registry: `22`.
- Targeted crawl scope: `8` tickers x `4` years = `32` ticker-years.
- Targeted crawl result:
  - `18` successful downloads.
  - `14` remaining `no_candidate` / `no_candidate_succeeded` outcomes.
- Pilot coverage by year after Round 2:
  - `2019`: `35/68` (`51.47%`)
  - `2020`: `43/68` (`63.24%`)
  - `2021`: `45/68` (`66.18%`)
  - `2022`: `45/68` (`66.18%`)
- Pilot covered ticker-years improved from `150` to `168`.
- Pilot unresolved ticker-years reduced from `106` to `88`.
- Pilot not-applicable ticker-years remains `16`.
- Remaining priority rows after bank hardening: `104`.

### Phase 5 Round 3 - Disclosure Repair

Completed the first disclosure repair pass after bank hardening.

- Target disclosure/detail/fallback tickers: `AGR`, `APG`, `BIC`, `BSI`, `BVH`, `CIG`, `CTS`, `DAT`, `HCM`, `ORS`, `SCR`, `SVC`, `TDC`, `VCI`, `VND`.
- Seed rule used for historical mirrors:
  - URL contains `BCTN` / `Baocaothuongnien`.
  - HTTP `200`.
  - PDF header is valid.
  - Page count is at least `10`.
  - `source_year` exactly matches the target year.
- Best year-aligned source entries seeded into registry: `47`.
- Targeted crawl scope: `15` tickers x `4` years = `60` ticker-years.
- Targeted crawl result:
  - `47` successful downloads.
  - `13` remaining `no_candidate` / `no_candidate_succeeded` outcomes.
- Pilot coverage by year after Round 3:
  - `2019`: `48/68` (`70.59%`)
  - `2020`: `54/68` (`79.41%`)
  - `2021`: `55/68` (`80.88%`)
  - `2022`: `55/68` (`80.88%`)
- Pilot covered ticker-years improved from `168` to `212`.
- Pilot unresolved ticker-years reduced from `88` to `44`.
- Pilot not-applicable ticker-years remains `16`.
- Remaining priority rows after disclosure repair: `60`.
- Remaining top action buckets:
  - `historical_year_source_seed`: `16`
  - `bank_ir_historical_hardening`: `14`
  - `disclosure_source_repair`: `13`
  - `historical_direct_pdf_seed`: `9`
  - `credible_historical_source_search`: `7`
  - `disclosure_detail_hardening`: `1`
- 2023 regression check remains `389/403` (`96.53%`).
- 2024 regression check remains `398/403` (`98.76%`).
- Test suite remains `98 passed`.
- Pilot has now passed the `>=60%` gate for all years in `2019-2022`, but full-universe backfill should still wait until the remaining priority queue is smaller and less noisy.

## Outstanding Issues

The active latest-year backlog is now the following 3 unresolved 2024 tickers:

- `DGW` (`p2`): `no_candidate_succeeded` via `disclosure_attachment`; current official page exposes corporate profile PDFs, while public sources found so far are link-announcement PDFs rather than the full annual report.
- `GEG` (`p1`): `no_candidate` via `disclosure_attachment`; official/public sources found so far expose link-announcement PDFs, not a full downloadable annual report.
- `SBA` (`p2`): `no_candidate` via `credible_public_fallback`; official source links to Google Drive but `robots.txt` blocks direct crawler access, and exchange mirrors found so far are only two-page disclosure PDFs.

The following 2024 rows are no longer treated as unresolved because the ticker was not yet listed:

- `GEL` (`p2`): `pre_listing_year`; official HOSE trading starts in 2026.
- `HPA` (`p1`): `pre_listing_year`; official HOSE trading starts in 2026.

No active master ticker is currently `unmapped_source`.

## Next Work

1. Resolve the remaining 3 latest-year tickers.

- For `DGW` and `GEG`, find the actual full report behind link-announcement PDFs without saving the announcement itself as a false positive.
- For `SBA`, find a non-blocked official/exchange/credible full-report mirror; do not bypass Google Drive robots rules.

2. Prepare the representative `2019-2022` historical pilot.

- Continue from [data/metadata/pilot_2019_2022_round3_priority.csv](data/metadata/pilot_2019_2022_round3_priority.csv).
- Treat the remaining 2023 unresolved rows as manual-review cleanup unless a verified full annual-report PDF is found.
- Use the remaining Round 3 action buckets to finish source seeding before full-universe backfill.
- Run a 2024 report-only baseline before each larger historical batch.
- 2023 has reached the `>=80%` gate; the representative `2019-2022` pilot has now passed `>=60%` for all four years after bank/disclosure hardening.
- Full `2019-2022` backfill should wait until the remaining Round 3 priority queue is reduced further or explicitly accepted as historical source gaps/manual review.

## Constraints

The crawler continues to respect:

- `robots.txt` when practical
- conservative request behavior
- no aggressive anti-bot bypass
- no paywall/authentication bypass
- no TLS downgrade in the normal HTTP path

Exchange challenge behavior remains in strict mode only through `--exchange-challenge-policy strict`.

## Notes

- Phase 1 is complete.
- Phase 2 is complete as a historical source-adapter milestone.
- Phase 3 scale-up 2024 is operational at `398/403`.
- 2023 pilot round 7 is complete at `389/403`; historical seeding, disclosure repair, parser/detail-flow hardening, verified source mapping, split-report support, and pre-listing classification improved coverage by `281` ticker-years from the initial pilot.
- Phase 4 has met the 2023 `>=80%` gate; the remaining `7` unresolved 2023 rows stay as manual-review cleanup.
- Phase 5 representative pilot Round 3 is complete for `2019-2022`; historical direct seeding plus bank/disclosure hardening raised pilot coverage to `70-81%`, and the next practical milestone is reducing the remaining `60` priority rows before a full-universe run.
