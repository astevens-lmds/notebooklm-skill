# NotebookLM Skill - Setup Guide

Step-by-step guide to get the NotebookLM skill working with Claude Code / OpenClaw.

## Prerequisites

- **Python 3.10+** installed
- **Google Chrome** installed (the skill uses a real Chrome instance)
- A **Google account** with access to [NotebookLM](https://notebooklm.google.com)
- At least one notebook created in NotebookLM with uploaded sources

## Step 1: Clone the Repository

```bash
git clone https://github.com/astevens-lmds/notebooklm-skill.git
cd notebooklm-skill
```

## Step 2: Install Dependencies

The `run.py` wrapper handles virtual environment creation automatically, but you can also set up manually:

```bash
python -m venv .venv
source .venv/bin/activate    # macOS/Linux
# .venv\Scripts\activate     # Windows

pip install -r requirements.txt
```

> **Note:** The key dependency is `patchright` (a Playwright fork with anti-detection features). It will download a Chromium binary on first run.

## Step 3: Authenticate with Google

This is the most important step. The skill needs a browser session with your Google login.

```bash
python scripts/run.py auth_manager.py setup
```

**What happens:**
1. A Chrome window opens and navigates to NotebookLM
2. You'll see the Google login page
3. **Log in with your Google account** (the one that has your notebooks)
4. Once you reach the NotebookLM homepage, the skill saves your session
5. The browser closes automatically

**Troubleshooting authentication:**
- If the browser doesn't open: ensure Chrome is installed and accessible
- If login times out: use `--timeout 15` for more time
- If you get CAPTCHA/2FA: complete them normally in the browser
- To check status: `python scripts/run.py auth_manager.py status`
- To re-authenticate: `python scripts/run.py auth_manager.py reauth`
- Sessions last approximately 7 days before needing renewal

## Step 4: Add Your Notebooks

Register your NotebookLM notebooks so the skill knows about them:

```bash
# Option A: Smart add (queries the notebook to discover its content)
python scripts/run.py ask_question.py \
  --question "What is this notebook about? Summarize briefly." \
  --notebook-url "https://notebooklm.google.com/notebook/YOUR_ID"

# Then add with discovered info:
python scripts/run.py notebook_manager.py add \
  --url "https://notebooklm.google.com/notebook/YOUR_ID" \
  --name "My Research Notes" \
  --description "Research papers on machine learning transformers" \
  --topics "ML,transformers,attention,research"

# Option B: Direct add (if you know the details)
python scripts/run.py notebook_manager.py add \
  --url "https://notebooklm.google.com/notebook/YOUR_ID" \
  --name "Project Docs" \
  --description "Internal project documentation and specs" \
  --topics "project,docs,specs"
```

**To find your notebook URL:** Open the notebook in NotebookLM → copy the URL from your browser's address bar.

## Step 5: Ask Questions

```bash
# Ask using the active notebook
python scripts/run.py ask_question.py --question "What are the key findings?"

# Ask a specific notebook
python scripts/run.py ask_question.py \
  --question "What does the document say about X?" \
  --notebook-id my-research-notes

# Skip cache for fresh answers
python scripts/run.py ask_question.py --question "Summarize chapter 3" --no-cache
```

## Step 6: Configure for Claude Code / OpenClaw

If using as an OpenClaw skill, the skill is auto-detected via `SKILL.md`. Just ensure:

1. The repo is cloned into your workspace or a known skills directory
2. Authentication is set up (Step 3)
3. At least one notebook is registered (Step 4)

Claude will automatically use this skill when you mention NotebookLM or ask to query your notebooks.

## Managing Notebooks

```bash
# List all notebooks
python scripts/run.py notebook_manager.py list

# Set active notebook
python scripts/run.py notebook_manager.py activate --id my-notebook

# Remove a notebook
python scripts/run.py notebook_manager.py remove --id old-notebook

# View stats
python scripts/run.py notebook_manager.py stats
```

## Cache Management

Answers are cached for 24 hours to avoid redundant browser sessions:

- Cache is automatic; repeated questions return instantly
- Use `--no-cache` to force a fresh query
- Cache files are stored in `data/cache/`

## Troubleshooting

| Problem | Solution |
|---------|----------|
| "Not authenticated" | Run `python scripts/run.py auth_manager.py setup` |
| Session expired | Run `python scripts/run.py auth_manager.py reauth` |
| Browser doesn't open | Ensure Chrome is installed; try `--show-browser` |
| Timeout waiting for answer | NotebookLM may be slow; try again or use `--show-browser` to debug |
| Wrong notebook | Check active notebook with `notebook_manager.py list`, switch with `activate` |
| Stale cached answer | Use `--no-cache` flag |
