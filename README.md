# RoofBot

AI-powered intake and triage system for roofing contractors. Automates client intake via SMS, WhatsApp, and voice.

This is a reusable template: all industry-specific content (company name, prompts, terminology, photo-analysis focus) lives in `config/`. See [CUSTOMIZE.md](CUSTOMIZE.md) to retarget it for a different industry (HVACBot, PlumbBot, etc.).

## Quick Start

### Prerequisites
- Python 3.11+
- Twilio account (free trial at twilio.com)
- Anthropic API key (console.anthropic.com)

### Setup

1. Clone this repo and navigate to it:
```bash
cd roofbot
```

2. Create a virtual environment:
```bash
python3 -m venv venv
source venv/bin/activate  # macOS/Linux
# or
venv\Scripts\activate  # Windows
```

3. Copy `.env.example` to `.env` and fill in your credentials:
```bash
cp .env.example .env
# Edit .env with your Twilio and Anthropic keys
```

4. Install dependencies:
```bash
pip install -r requirements.txt
```

5. Start the server:
```bash
python -m src.app
```

6. In another terminal, expose to Twilio via Ngrok:
```bash
ngrok http 5000
```

7. Update Twilio webhook to your Ngrok URL

## Project Structure

```
src/
  ├── app.py          # Main Flask app
  ├── handlers/       # API integrations
  └── utils/          # Helper functions
config/               # App configuration
tests/                # Unit tests
client_states/        # Client conversation data (git ignored)
```

## Features

- ✅ SMS/WhatsApp intake
- ✅ Claude-powered conversation flow
- ✅ Photo analysis (coming soon)
- ✅ Voice support (coming soon)
- ✅ State persistence

## Development

Run tests:
```bash
pytest tests/
```

Format code:
```bash
black src/
```

## Deployment

(Instructions for Phase 3)
