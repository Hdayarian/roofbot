"""
Voice handler v2 - Multilingual recording-based approach.
Supported languages, field order, and prompt wording all come from
config/industry.json and config/prompts.json - see CUSTOMIZE.md.
"""

import os
import requests
from dotenv import load_dotenv
from google.cloud import speech_v1
from anthropic import Anthropic
from src.utils.logging import get_logger
from src.utils.config_loader import (
    build_language_menu,
    get_voice_greeting as _get_voice_greeting,
    get_voice_completion,
    get_language,
    get_language_digit_map,
    get_language_name,
    get_field_keys,
    get_field,
    get_field_list_text,
    format_prompt,
    extract_urgency_from_text,
)

load_dotenv()
logger = get_logger(__name__)

# Initialize clients
anthropic_client = Anthropic()
speech_client = speech_v1.SpeechClient()

TWILIO_ACCOUNT_SID = os.getenv('TWILIO_ACCOUNT_SID')
TWILIO_AUTH_TOKEN = os.getenv('TWILIO_AUTH_TOKEN')


def get_language_menu() -> str:
    """Get language selection menu, built from configured languages."""
    return build_language_menu()


def get_language_map() -> dict:
    """Map of IVR digit -> language code, e.g. {'1': 'en', '2': 'fa', ...}."""
    return get_language_digit_map()


def get_voice_greeting(language_code: str = 'en') -> str:
    """Get greeting in specified language."""
    return _get_voice_greeting(language_code)


def get_language_codes(language_key: str) -> tuple:
    """Get speech-to-text and TTS language codes."""
    lang = get_language(language_key)
    return lang['stt_locale'], lang['tts_locale']


def get_next_voice_question(conversation_history: list, user_message: str, collected_data: dict, language_code: str = 'en') -> str:
    """
    Get Claude's voice question in specified language.

    Args:
        conversation_history: List of {role, content} dicts
        user_message: User's voice response (transcribed)
        collected_data: Dict of collected fields
        language_code: Language code (as configured in config/industry.json)

    Returns:
        Claude's next question in specified language
    """

    # Determine what's still needed, in the order defined by config/industry.json
    next_field_key = None
    for key in get_field_keys():
        if not collected_data.get(key):
            next_field_key = key
            break

    if next_field_key is None:
        # Intake complete
        return get_voice_completion(language_code)

    field = get_field(next_field_key)
    next_field = field['next_field_description']
    next_field_hint = f" (e.g., {field['example']})" if field.get('example') else ""

    # Format collected data
    collected_str = "None yet" if not any(collected_data.values()) else "\n".join(
        f"- {k}: {v}" for k, v in collected_data.items() if v
    )

    system_prompt = format_prompt(
        'voice_system_prompt',
        language=get_language_name(language_code),
        field_list=get_field_list_text(),
        collected_data=collected_str,
        next_field=next_field,
        next_field_hint=next_field_hint,
    )

    # Add user message
    conversation_history.append({
        'role': 'user',
        'content': user_message if user_message else f"[Client provided their {next_field}]"
    })

    try:
        response = anthropic_client.messages.create(
            model='claude-opus-4-6',
            max_tokens=80,  # VERY short for voice
            system=system_prompt,
            messages=conversation_history
        )

        assistant_message = response.content[0].text

        # Add to history
        conversation_history.append({
            'role': 'assistant',
            'content': assistant_message
        })

        logger.debug(f"Voice question ({language_code}): {assistant_message[:100]}")
        return assistant_message

    except Exception as e:
        logger.error(f"Claude voice error: {e}", exc_info=True)
        raise


def transcribe_voice_recording(recording_url: str, language_code: str = 'en-US') -> str:
    """
    Download and transcribe voice recording in specified language.

    Args:
        recording_url: Twilio recording URL
        language_code: Google Cloud STT locale (e.g., 'en-US', 'fa-IR', 'fr-FR')

    Returns:
        Transcribed text
    """
    try:
        logger.debug(f"Transcribing ({language_code}): {recording_url}")

        # Download recording from Twilio
        response = requests.get(
            recording_url,
            auth=(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN)
        )
        response.raise_for_status()

        audio_content = response.content
        logger.debug(f"Downloaded {len(audio_content)} bytes of audio")

        # Transcribe with Google Speech-to-Text in specified language
        audio = speech_v1.RecognitionAudio(content=audio_content)
        config = speech_v1.RecognitionConfig(
            encoding=speech_v1.RecognitionConfig.AudioEncoding.LINEAR16,
            sample_rate_hertz=8000,  # Twilio uses 8kHz
            language_code=language_code,  # Specified language
        )

        response = speech_client.recognize(config=config, audio=audio)

        if response.results:
            transcript = response.results[0].alternatives[0].transcript
            logger.info(f"Transcribed ({language_code}): {transcript}")
            return transcript
        else:
            logger.warning("No transcription results")
            return ""

    except Exception as e:
        logger.error(f"Transcription error: {e}", exc_info=True)
        return ""


def extract_voice_field(text: str, field_type: str) -> str:
    """Extract data from transcribed voice."""
    if field_type == 'urgency':
        return extract_urgency_from_text(text)

    return text.strip()


def get_repeat_customer_prompt(customer_name: str, last_issue: str) -> str:
    """Get greeting for repeat customers."""
    return format_prompt('repeat_customer_prompt', name=customer_name, last_issue=last_issue)


def is_customer_returning(phone: str) -> tuple:
    """
    Check if customer is returning.
    Returns: (is_returning: bool, customer_info: dict or None)
    """
    from src.utils.database import get_customer_by_phone, get_latest_intake

    customer = get_customer_by_phone(phone)

    if not customer:
        return False, None

    intake = get_latest_intake(customer['id'])

    return True, {
        'customer': customer,
        'intake': intake
    }


if __name__ == '__main__':
    print("Voice handler v2 (multilingual) loaded")
