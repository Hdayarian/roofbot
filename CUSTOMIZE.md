# Customizing this template for a new industry

This app (originally RoofBot) was built for a roofing company, but almost
every piece of industry-specific content — company name, wording, terminology,
languages, urgency levels, the photo-analysis prompt, and email templates —
lives in three JSON files under `config/`. The Python code reads from those
files instead of hardcoding "roofing" anywhere, so retargeting the app for a
new industry (HVACBot, PlumbBot, ElectricBot, ...) is mostly a matter of
editing config, not code.

## Quick start

1. Copy this whole project folder to a new location (e.g. `roofbot/` → `hvacbot/`).
2. Edit the three files in `config/` (below).
3. Update `.env` with the new business's Twilio/Anthropic/Gmail credentials.
4. Run it. That's it — no Python changes required for a typical retarget.

## The three config files

### `config/industry.json`

The core identity and data model. Fields:

| Key | What it controls |
|---|---|
| `industry_name` | Used in prompts sent to Claude (e.g. "You are an AI intake assistant for a **{industry_name}** company...") |
| `company_name` | Spoken/written to customers (e.g. "Welcome to **{company_name}**") |
| `bot_name` | Internal name, shown in the dashboard title/header and logs |
| `service_area` | City/region mentioned in the Claude system prompt |
| `subject_noun` | The thing being inspected/photographed (e.g. "roof", "furnace", "electrical panel") |
| `issue_noun` | Short phrase for what's wrong (e.g. "roofing issue", "HVAC issue") |
| `default_issue_description` | Fallback phrase for repeat-customer greetings when there's no prior issue on file (write out the article, e.g. `"a roofing issue"` vs `"an electrical issue"`, to sidestep a/an grammar) |
| `team_label` | Who calls the customer back (e.g. "specialist", "technician") |
| `dashboard_tagline` | Subtitle shown under the dashboard header |
| `languages` | Ordered list of `{code, name, digit, stt_locale, tts_locale}` for the voice IVR language menu. Add/remove languages here; the IVR menu, Google STT locale, and completion messages all follow this list. |
| `fields` | **Ordered** list of intake fields. This order is the order questions are asked in, on both voice and SMS. Each entry: `key` (must match the database schema - see "What's intentionally NOT configurable" below), `label`, optional `example`, `next_field_description` (how it's referred to when Claude asks for it), and optional `transform` (`"uppercase"`) or `extract` (`"urgency"`) hints used when parsing a spoken answer. |
| `urgency_levels` | Ordered list of `{label, keywords}`. Free-text urgency answers (voice transcripts, SMS text) are matched against `keywords` in order; the **last** entry is the default when nothing matches, so put your catch-all last. |

### `config/prompts.json`

All user-facing strings and the templates sent to Claude: welcome message,
IVR prompts, error messages, per-language voice greetings/completions, the
intake system prompt, the voicemail-extraction prompt, and the email
subject/heading. Templates use `{placeholder}` syntax (Python `str.format`)
and are filled in with values from `industry.json` automatically (you can
reference `{industry_name}`, `{company_name}`, `{bot_name}`, `{service_area}`,
`{subject_noun}`, `{issue_noun}`, `{team_label}` in any template), plus
call-specific values like `{name}`, `{last_issue}`, `{urgency}`, etc.

To translate a language, edit `voice_greetings` and `voice_completion` -
each is keyed by the language `code` from `industry.json`.

### `config/photo_analysis.json`

Controls what Claude vision looks for in an uploaded/texted photo, and how
the response is turned into a short SMS reply:

- `analysis_prompt` - the vision prompt sent to Claude (uses `{subject_noun}`)
- `issue_keywords` / `default_issue_label` - keyword → label mapping used to
  tag visible issues (e.g. for HVAC: `{"label": "Refrigerant leak", "keywords": ["refrigerant", "freon leak"]}`)
- `urgency_keywords` / `default_urgency_label` - same idea, for urgency
- `default_recommendation`, `no_analysis_message`, `analysis_reply_prefix`

## Worked example: turning RoofBot into HVACBot

`config/industry.json` (excerpt):

```json
{
  "industry_name": "HVAC",
  "company_name": "Acme HVAC Services",
  "bot_name": "HVACBot",
  "service_area": "Toronto, Canada",
  "subject_noun": "furnace",
  "issue_noun": "HVAC issue",
  "default_issue_description": "an HVAC issue",
  "team_label": "technician",
  "dashboard_tagline": "Manage HVAC service requests and customer intakes",
  ...
}
```

`config/prompts.json` - no structural changes needed, just re-read after the
`industry.json` edits above (the templates already pull `{industry_name}`,
`{company_name}`, etc. from there). Only touch `prompts.json` directly if you
want different wording, not just different nouns - e.g. changing
`"welcome_message"` from a friendly SMS greeting to something more formal.

`config/photo_analysis.json` (excerpt):

```json
{
  "subject_noun": "furnace",
  "analysis_prompt": "Analyze this {subject_noun} photo BRIEFLY...",
  "issue_keywords": [
    { "label": "Gas leak", "keywords": ["gas smell", "leak"] },
    { "label": "Rust/corrosion", "keywords": ["rust", "corrosion"] },
    { "label": "Frayed wiring", "keywords": ["wiring", "frayed", "exposed"] }
  ],
  ...
}
```

That's the whole retarget for a typical industry - no changes to `src/`.

## What's intentionally NOT configurable

To keep this template simple, a few things stay fixed in code rather than
becoming config, because config could tell them but code guarantees them:

- **The intake field *keys*** (`name`, `postal_code`, `unit_number`, `issue`,
  `urgency`, `visit_time`) are wired into `src/utils/database.py`'s schema
  and the dashboard templates. You can rename how a field is *described*
  (its `label`) in `industry.json`, but not its underlying key, without also
  updating the database schema and `templates/*.html`. If a new industry
  genuinely needs a different field (e.g. "equipment model number" instead
  of "unit number"), that's a small code change in `database.py` +
  `templates/`, not just config.
- **Python identifiers** like `analyze_roof_photo()` in
  `src/handlers/photo_handler.py` still say "roof" internally. These are
  function names, not user-facing text - harmless to leave, safe to rename
  if you want tidier code.
- **The database filename** (`roofbot.db`, in `src/utils/database.py`), the
  **log filename prefix** (`roofbot_YYYYMMDD.log`, in `src/utils/logging.py`),
  and the **project/repo folder name** - rename these by hand if you want a
  clean break between instances of the app.
- **`src/handlers/voice_handler.py`** (no `_v2` suffix) is an earlier,
  unused version of the voice handler, superseded by `voice_handler_v2.py`.
  It's still full of hardcoded "roofing" text; nothing imports it, so it's
  safe to ignore or delete.
- **Emoji/icons** in `templates/dashboard.html` and `templates/intake_detail.html`
  (e.g. the 🏠 house icon) are static HTML, not config. Swap them by hand if
  the emoji doesn't fit the new industry.

## Checklist for a new industry

- [ ] Copy the project folder
- [ ] Edit `config/industry.json` (company info, fields, languages, urgency levels)
- [ ] Edit `config/prompts.json` (wording, translations)
- [ ] Edit `config/photo_analysis.json` (what to look for in photos)
- [ ] Update `.env` (new Twilio number, Anthropic key, Gmail sender - see `.env.example`)
- [ ] Run `python -m src.app` and smoke-test `/voice`, `/webhook`, and `/dashboard`
- [ ] Search the repo for any remaining mentions of the old industry name you want to change (`grep -ri roofing .` from the project root) - by design there shouldn't be any left in `src/` or `templates/`, but double-check `README.md`, `Makefile`, and other docs, which are not part of the runtime config system
