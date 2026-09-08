"""
Loads industry-specific configuration from config/*.json.

To retarget this app at a new industry (e.g. HVACBot, PlumbBot), edit the
files in config/ - nothing in this module needs to change. See CUSTOMIZE.md.
"""

import json
import os
from functools import lru_cache

CONFIG_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'config')


def _load_json(filename: str) -> dict:
    path = os.path.join(CONFIG_DIR, filename)
    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f)


@lru_cache(maxsize=1)
def get_industry_config() -> dict:
    return _load_json('industry.json')


@lru_cache(maxsize=1)
def get_prompts_config() -> dict:
    return _load_json('prompts.json')


@lru_cache(maxsize=1)
def get_photo_analysis_config() -> dict:
    return _load_json('photo_analysis.json')


def get_fields() -> list:
    """Ordered list of intake field definitions, e.g. [{key, label, ...}, ...]."""
    return get_industry_config()['fields']


def get_field_keys() -> list:
    """Ordered list of intake field keys, e.g. ['name', 'postal_code', ...]."""
    return [f['key'] for f in get_fields()]


def get_field(key: str) -> dict:
    for f in get_fields():
        if f['key'] == key:
            return f
    raise KeyError(f"No field configured with key '{key}'")


def get_languages() -> list:
    """Ordered list of language definitions."""
    return get_industry_config()['languages']


def get_language_digit_map() -> dict:
    """{'1': 'en', '2': 'fa', ...}"""
    return {lang['digit']: lang['code'] for lang in get_languages()}


def get_language(code: str) -> dict:
    for lang in get_languages():
        if lang['code'] == code:
            return lang
    return get_languages()[0]


def get_language_name(code: str) -> str:
    return get_language(code)['name']


def build_language_menu() -> str:
    """Build the spoken language-selection menu from configured languages."""
    prompts = get_prompts_config()
    languages = get_languages()

    options = [f"{lang['digit']} for {lang['name']}" for lang in languages]
    if len(options) > 1:
        options_text = ", ".join(options[:-1]) + f", or {options[-1]}"
    else:
        options_text = options[0]

    return f"{prompts['language_menu_intro']} Press {options_text}."


def get_urgency_levels() -> list:
    """Ordered list of {label, keywords} - order defines match priority; last is the default."""
    return get_industry_config()['urgency_levels']


def extract_urgency_from_text(text: str) -> str:
    """Classify free text into a configured urgency label."""
    text_lower = text.lower()
    levels = get_urgency_levels()

    for level in levels[:-1]:
        if any(keyword in text_lower for keyword in level['keywords']):
            return level['label']

    return levels[-1]['label']


def get_urgency_options_text() -> str:
    """'Immediate/This week/Next few weeks/Planning ahead' for prompt templates."""
    return "/".join(level['label'] for level in get_urgency_levels())


def get_field_list_text() -> str:
    """Numbered field list for prompt templates, e.g. '1. First name (e.g., ...)\\n2. ...'."""
    lines = []
    for i, f in enumerate(get_fields(), start=1):
        label = f['label'].capitalize()
        if f.get('example'):
            lines.append(f"{i}. {label} (e.g., {f['example']})")
        else:
            lines.append(f"{i}. {label}")
    return "\n".join(lines)


def _industry_context() -> dict:
    """Flat industry.json values usable as placeholders in prompt templates."""
    industry = get_industry_config()
    return {
        'industry_name': industry.get('industry_name'),
        'company_name': industry.get('company_name'),
        'bot_name': industry.get('bot_name'),
        'service_area': industry.get('service_area'),
        'subject_noun': industry.get('subject_noun'),
        'issue_noun': industry.get('issue_noun'),
        'team_label': industry.get('team_label'),
    }


def format_prompt(key: str, **kwargs) -> str:
    """
    Get a prompt template from prompts.json and format it with industry
    context (industry_name, company_name, bot_name, etc.) plus any extra
    kwargs supplied by the caller.
    """
    template = get_prompts_config()[key]
    context = {**_industry_context(), **kwargs}
    return template.format(**context)


def get_voice_greeting(language_code: str) -> str:
    prompts = get_prompts_config()
    template = prompts['voice_greetings'].get(language_code, prompts['voice_greetings']['en'])
    return template.format(**_industry_context())


def get_voice_completion(language_code: str) -> str:
    prompts = get_prompts_config()
    template = prompts['voice_completion'].get(language_code, prompts['voice_completion']['en'])
    return template.format(**_industry_context())
