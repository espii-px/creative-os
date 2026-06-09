# Creative OS

Automated ad creative pipeline that turns Meta ad performance data into production-ready video briefs.

## Pipeline Flow

```
Sync Client Profiles (Google Sheets)
    |
Pull Meta Ad Data (7-day rolling window)
    |
Generate Newsletter + Concept Recommendations (Claude AI)
    |
Write Full Ad Scripts (4 hooks + body + CTA per concept)
    |
Create Google Docs Briefs (template-based, editor-ready)
    |
Push to ClickUp (tasks with custom fields + brief links)
```

## Setup

1. Add your Google service account credentials as `credentials.json`
2. Set up OAuth credentials for Google Drive write access
3. Configure your `.env` with API keys:
   - `META_ACCESS_TOKEN` - Facebook Marketing API
   - `ANTHROPIC_API_KEY` - Claude API
   - `CLICKUP_TOKEN` - ClickUp API
4. Create client profile Google Sheets using `setup_template.py`

## Usage

```bash
# Full pipeline
python pipeline.py --client attic

# Dry run (no Drive/ClickUp writes)
python pipeline.py --client attic --dry-run

# Specific concepts only
python pipeline.py --client attic --concepts 0,1,2
```

## Client Onboarding

Run `setup_template.py` to create a client profile Google Sheet template, then duplicate it into each client's Drive folder.

## n8n Deployment

The pipeline can also run as modular n8n workflows with a form trigger for team access.
