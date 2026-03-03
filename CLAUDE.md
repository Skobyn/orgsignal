# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

OrgSignal is a Python CLI tool that generates B2B lead intelligence from public GitHub data. It discovers GitHub organizations matching an Ideal Customer Profile (ICP), analyzes their repos, identifies decision makers, and uses Claude AI to synthesize lead records with personalized outreach emails.

## Commands

```bash
# Install dependencies
pip install -r requirements.txt

# Run the tool
python -m orgsignal.main

# Verify the package loads
python -c "import orgsignal; print(orgsignal.__version__)"
```

There is no test suite, linter config, or build step.

## Configuration

- **`.env`** — API keys (`ANTHROPIC_API_KEY`, `GITHUB_TOKEN`). Copy from `.env.example`.
- **`config.yaml`** — ICP definition: search topics/languages, contributor bounds, company info for email personalization, output format (csv/json), and minimum score threshold.

## Architecture

Five-stage pipeline orchestrated by `main.py`:

1. **Discovery** (`github_scanner.py`) — Searches GitHub repos by topics/languages, deduplicates to unique orgs, filters by contributor count.
2. **Analysis** (`repo_analyzer.py`) — Extracts tech stack (languages + framework detection via keyword signals), activity level (days since last push), and pain signals from open issue labels.
3. **Contributor ID** (`contributor_finder.py`) — Ranks top contributors, enriches with GitHub profile data, scores leadership likelihood from bio keywords/followers/email presence.
4. **Synthesis** (`claude_synthesizer.py`) — Sends structured org intelligence to Claude (claude-sonnet-4-20250514), gets back JSON with prospect score (1-10), pain points, and drafted email.
5. **Output** (`output_handler.py`) — Filters by `min_score`, writes CSV (21 columns) or JSON to `output/` directory.

## Key Implementation Details

- **Rate limiting**: 0.3s delay between GitHub API calls with automatic retry on 429. 1-second pause between orgs in the main loop.
- **Claude JSON extraction**: Prompts enforce "Return ONLY valid JSON" with a post-processing step that strips markdown fences if the model wraps output anyway.
- **Flagship repo**: The org repo with the most stars is used as the representative repo for issue/pain-point analysis.
- **Activity classification**: Very High (<7 days), High (<30), Medium (<90), Low (<365), Inactive (>365 — filtered out).
- **Framework detection**: `FRAMEWORK_SIGNALS` dict in `repo_analyzer.py` maps 18 frameworks by keyword matching against repo name, description, and topics.
- **Leadership scoring**: Weighted by bio keywords (founder/cto/vp), follower count, public email, and website presence.

## External Dependencies

- **GitHub REST API** (v2022-11-28) — Authenticated via `GITHUB_TOKEN`. 5,000 req/hr with token.
- **Anthropic Claude API** — Used only in `claude_synthesizer.py`. ~$0.003 per lead at Sonnet rates.
- **Python packages**: `anthropic`, `requests`, `python-dotenv`, `pyyaml` (4 total).
