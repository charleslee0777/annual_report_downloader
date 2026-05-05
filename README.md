# Vietnam Annual Report Crawler

Python crawler for downloading annual reports of Vietnamese listed companies by ticker and year.

The project is designed around safe crawling defaults:

- prefers official investor-relations and exchange disclosure sources
- respects `robots.txt` when practical
- uses conservative request behavior
- does not aggressively bypass anti-bot protections

## What It Does

- reads tickers from `data/tickers.txt`
- crawls a configurable year range
- downloads PDFs into `data/downloads/{ticker}/{year}/`
- writes success metadata to `data/metadata/reports.csv`
- writes crawl outcomes to `data/metadata/crawl_results.csv`
- produces coverage, audit, execution, and batch-health reports under `data/metadata/`

## Project Layout

```text
data/
  tickers.txt
  downloads/
  metadata/
  logs/
src/
  main.py
  annual_report_crawler/
tests/
README.md
```

Main entrypoint:

- [src/main.py](/d:/annual_report_downloader/src/main.py)

Status and audit documents:

- [PHASE_STATUS.md](/d:/annual_report_downloader/PHASE_STATUS.md)
- [MODULE_AUDIT.md](/d:/annual_report_downloader/MODULE_AUDIT.md)

## Requirements

- Python `>= 3.11`

Core dependencies are defined in [pyproject.toml](/d:/annual_report_downloader/pyproject.toml):

- `requests`
- `beautifulsoup4`
- `lxml`
- `pandas`
- `pypdf`
- `tenacity`

Optional browser support:

- `playwright`

## Installation

Create and activate a virtual environment, then install the project:

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -e .[dev]
```

If you want optional Playwright support for JS-dependent pages:

```bash
pip install -e .[dev,browser]
python -m playwright install chromium
```

## Ticker Input

Default ticker file:

- [data/tickers.txt](/d:/annual_report_downloader/data/tickers.txt)

Format:

```text
FPT
VNM
HPG
```

One ticker per line, uppercase preferred.

For larger universes, the project also supports a master CSV input:

```text
ticker,company_name,exchange,sector,registry_status,priority_group,official_website,ir_url
FPT,FPT Corporation,HOSE,Technology,verified,p0,https://fpt.com,https://fpt.com/en/ir
```

Use the CSV as the operational source of truth, then generate simple `.txt` batch files for runtime crawling.

## Basic Usage

Run the crawler for all default tickers in a year range:

```bash
python src/main.py --start-year 2024 --end-year 2024 --resume
```

Run against a custom ticker file:

```bash
python src/main.py --tickers-file data/tickers.txt --start-year 2023 --end-year 2024
```

Run from a master CSV universe:

```bash
python src/main.py --tickers-master-file data/tickers_master.csv --start-year 2024 --end-year 2024 --resume
```

Generate batch `.txt` files from the master CSV:

```bash
python src/main.py --tickers-master-file data/tickers_master.csv --generate-batch-files --batch-file-size 25 --report-only
```

Run with browser rendering enabled by default, or explicitly disable it:

```bash
python src/main.py --headless
python src/main.py --no-headless
```

Generate reports only, without crawling:

```bash
python src/main.py --report-only
```

## CLI Options

Supported options in [src/main.py](/d:/annual_report_downloader/src/main.py):

- `--tickers-file`
- `--tickers-master-file`
- `--master-priority-group`
- `--master-registry-status`
- `--generate-batch-files`
- `--batch-output-dir`
- `--batch-file-size`
- `--exchange-challenge-policy strict`
- `--start-year`
- `--end-year`
- `--headless` / `--no-headless`
- `--max-workers`
- `--resume`
- `--report-only`
- `--audit-only`
- `--year-order newest|oldest`
- `--batch-size`
- `--batch-index`
- `--retry-failed`
- `--max-retries-per-ticker-year`
- `--stall-hours`
- `--reload-registry`

Notes:

- `--tickers-master-file` takes precedence over `--tickers-file` when provided.
- `--generate-batch-files` writes one-ticker-per-line files under `data/batches/` by default.
- `--resume` skips ticker-year pairs already covered or checkpointed.
- `--report-only` regenerates coverage/audit/execution outputs without fetching sources.
- `--audit-only` skips crawling and still refreshes audit outputs.
- `--reload-registry` forces the registry to reload from disk before the run starts.
- `--exchange-challenge-policy strict` documents the current production-safe behavior; no bypass mode is enabled.

## Batch and Multi-Year Runs

Newest-first incremental batch:

```bash
python src/main.py --start-year 2019 --end-year 2024 --year-order newest --batch-size 7 --batch-index 2 --resume
```

Run a generated batch file:

```bash
python src/main.py --tickers-file data/batches/batch_001.txt --start-year 2024 --end-year 2024 --resume
```

Retry failed ticker-years within the configured cap:

```bash
python src/main.py --start-year 2024 --end-year 2024 --resume --retry-failed --max-retries-per-ticker-year 2
```

## Outputs

### Downloads

Downloaded files are stored as:

- `data/downloads/{ticker}/{year}/{ticker}_{year}.pdf`
- `data/downloads/{ticker}/{year}/{ticker}_{year}_2.pdf`

### Success Metadata

Success-only records:

- [data/metadata/reports.csv](/d:/annual_report_downloader/data/metadata/reports.csv)

Typical columns:

- `ticker`
- `company_name`
- `year`
- `source_url`
- `document_title`
- `file_path`
- `file_size`
- `sha256`
- `download_status`
- `http_status`
- `detected_language`
- `created_at`

### Crawl Outcomes

Per ticker-year outcomes:

- [data/metadata/crawl_results.csv](/d:/annual_report_downloader/data/metadata/crawl_results.csv)

### Coverage and Reporting

- [data/metadata/coverage_summary.md](/d:/annual_report_downloader/data/metadata/coverage_summary.md)
- [data/metadata/coverage_by_year.csv](/d:/annual_report_downloader/data/metadata/coverage_by_year.csv)
- [data/metadata/coverage_by_source_family.csv](/d:/annual_report_downloader/data/metadata/coverage_by_source_family.csv)
- [data/metadata/coverage_by_source_type.csv](/d:/annual_report_downloader/data/metadata/coverage_by_source_type.csv)
- [data/metadata/unresolved_by_year.csv](/d:/annual_report_downloader/data/metadata/unresolved_by_year.csv)

### Audit Outputs

- [data/metadata/audit_summary.md](/d:/annual_report_downloader/data/metadata/audit_summary.md)
- [data/metadata/audit_duplicates.csv](/d:/annual_report_downloader/data/metadata/audit_duplicates.csv)
- [data/metadata/audit_split_reports.csv](/d:/annual_report_downloader/data/metadata/audit_split_reports.csv)
- [data/metadata/audit_registry_health.csv](/d:/annual_report_downloader/data/metadata/audit_registry_health.csv)
- [data/metadata/audit_broken_sources.csv](/d:/annual_report_downloader/data/metadata/audit_broken_sources.csv)
- [data/metadata/audit_stale_sources.csv](/d:/annual_report_downloader/data/metadata/audit_stale_sources.csv)
- [data/metadata/audit_registry_drift.csv](/d:/annual_report_downloader/data/metadata/audit_registry_drift.csv)
- [data/metadata/audit_coverage_alerts.csv](/d:/annual_report_downloader/data/metadata/audit_coverage_alerts.csv)

### Execution and Batch Health

- [data/metadata/run_plan.csv](/d:/annual_report_downloader/data/metadata/run_plan.csv)
- [data/metadata/batch_manifest.csv](/d:/annual_report_downloader/data/metadata/batch_manifest.csv)
- [data/metadata/execution_manifest.csv](/d:/annual_report_downloader/data/metadata/execution_manifest.csv)
- [data/metadata/restart_manifest.csv](/d:/annual_report_downloader/data/metadata/restart_manifest.csv)
- [data/metadata/batch_health.csv](/d:/annual_report_downloader/data/metadata/batch_health.csv)

## Registry and Source Mapping

Ticker-source mapping is data-driven:

- [data/source_registry.json](/d:/annual_report_downloader/data/source_registry.json)

This file defines:

- company name
- exchange
- preferred source family
- known domains
- official sources
- exchange sources
- fallback sources

If you update the registry and want the current process to pick it up immediately, use:

```bash
python src/main.py --reload-registry --report-only
```

## Testing

Run the test suite:

```bash
python -m pytest -q
```

The project currently includes unit, integration-style, batching, reporting, audit, and orchestration tests.

## Safety Policy

The crawler is intentionally conservative:

- respects `robots.txt` when practical
- does not aggressively bypass anti-bot protections
- does not downgrade TLS behavior in the normal HTTP path
- uses Playwright only as an optional, bounded fallback for supported scenarios

This means some sources may remain unresolved even if a human can eventually retrieve them manually.

## Known Limits

- coverage depends heavily on source accessibility and source quality
- some exchange download endpoints may return challenge pages instead of PDF payloads
- some companies expose only partial or split annual reports
- registry quality still determines real-world coverage

For current operational status, see:

- [PHASE_STATUS.md](/d:/annual_report_downloader/PHASE_STATUS.md)
- [MODULE_AUDIT.md](/d:/annual_report_downloader/MODULE_AUDIT.md)

## Development Notes

Useful commands:

```bash
python -m pytest -q
python src/main.py --report-only
python src/main.py --audit-only
python src/main.py --start-year 2024 --end-year 2024 --resume
```

If you extend the crawler:

- keep source logic in source-family adapters instead of hardcoding ticker-specific scraping
- prefer registry/config changes over code duplication
- add tests for parser/discovery/reporting changes
- preserve the current safe crawling policy by default
