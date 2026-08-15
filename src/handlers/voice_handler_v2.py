"""
Voice handler v2 - Multilingual recording-based approach.
Supports: English, Persian, French, Mandarin, Hindi
"""

import os
import requests
from dotenv import load_dotenv
from google.cloud import speech_v1
from anthropic import Anthropic
from src.utils.logging import get_logger

load_dotenv()
logger = get_logger(__name__)

# Initialize clients
anthropic_client = Anthropic()
speech_client = speech_v1.SpeechClient()

TWILIO_ACCOUNT_SID = os.getenv('TWILIO_ACCOUNT_SID')
TWILIO_AUTH_TOKEN = os.getenv('TWILIO_AUTH_TOKEN')

# Language-specific prompts and greetings
VOICE_PROMPTS = {
    'en': {
        'language_menu': "Please select your language. Press 1 for English, 2 for Persian, 3 for French, 4 for Mandarin, or 5 for Hindi.",
        'voice_greeting': "Hi! I'm here to help with your roofing issue. What's your first name?",
        'language_code': 'en-US',
        'tts_language': 'en-US',
        'completion': "Perfect! We have all the information we need. A specialist will call you within the next hour. Thank you!",
    },
    'fa': {  # Persian/Farsi
        'voice_greeting': "سلام! من اینجا هستم تا در مورد مشکل سقف شما کمک کنم. نام شما چیست؟",
        'language_code': 'fa-IR',
        'tts_language': 'fa-IR',
        'completion': "عالی! ما تمام اطلاعات را داریم. یک متخصص در طول ساعت بعد با شما تماس خواهد گرفت. متشکرم!",
    },
    'fr': {  # French
        'voice_greeting': "Bonjour! Je suis là pour vous aider avec votre problème de toiture. Quel est votre nom?",
        'language_code': 'fr-FR',
        'tts_language': 'fr-FR',
        'completion': "Parfait! Nous avons toutes les informations. Un spécialiste vous appellera dans l'heure. Merci!",
    },
    'zh': {  # Mandarin Chinese
        'voice_greeting': "你好！我在这里帮助您解决屋顶问题。你叫什么名字?",
        'language_code': 'zh-CN',
        'tts_language': 'zh-CN',
        'completion': "完美！我们有了所有信息。专家将在一小时内给您打电话。谢谢！",
    },
    'hi': {  # Hindi
        'voice_greeting': "नमस्ते! मैं आपकी छत की समस्या में मदद करने के लिए यहां हूं। आपका नाम क्या है?",
        'language_code': 'hi-IN',
        'tts_language': 'hi-IN',
        'completion': "बिल्कुल! हमारे पास सभी जानकारी है। एक विशेषज्ञ एक घंटे में आपको कॉल करेगा। धन्यवाद!",
    }
}

VOICE_SYSTEM_PROMPT_TEMPLATE = """You are a professional roofing intake assistant.

CRITICAL INSTRUCTION: You MUST respond ONLY in ENGLISH, regardless of what language the customer speaks.

The customer is speaking in {language}. You understand their language and will read their input in {language}.
However, you MUST respond ONLY IN ENGLISH. Do not respond in {language}. Do not translate to {language}.

RESPOND ONLY IN ENGLISH.

Collect these pieces of information:
1. Customer's first name
2. Postal code (e.g., V6B 1A1)
3. House/unit number (e.g., 313 or 9399)
4. Roofing issue description
5. Urgency level
6. Preferred visit time

Rules:
- Keep responses SHORT (1 sentence max)
- Ask ONE question at a time
- Be friendly and professional
- RESPOND ONLY IN ENGLISH (not {language})
- For postal code: just the code (V6B 1A1 format)
- For unit/house number: just the number(s)

Collected information:
{collected_data}

Next, ask for: {next_field}

REMINDER: Answer in ENGLISH only."""


def get_language_menu() -> str:
    """Get language selection menu."""
    return VOICE_PROMPTS['en']['language_menu']


def get_voice_greeting(language_code: str = 'en') -> str:
    """Get greeting in specified language."""
    lang_data = VOICE_PROMPTS.get(language_code, VOICE_PROMPTS['en'])
    return lang_data['voice_greeting']


def get_language_codes(language_key: str) -> tuple:
    """Get speech-to-text and TTS language codes."""
    lang_data = VOICE_PROMPTS.get(language_key, VOICE_PROMPTS['en'])
    return lang_data['language_code'], lang_data['tts_language']


def get_next_voice_question(conversation_history: list, user_message: str, collected_data: dict, language_code: str = 'en') -> str:
    """
    Get Claude's voice question in specified language.
    
    Args:
        conversation_history: List of {role, content} dicts
        user_message: User's voice response (transcribed)
        collected_data: Dict of collected fields
        language_code: Language code ('en', 'fa', 'fr', 'zh', 'hi')
    
    Returns:
        Claude's next question in specified language
    """
    
        # Determine what's still needed
    if not collected_data.get('name'):
        next_field = "name"
    elif not collected_data.get('postal_code'):
        next_field = "postal code"
    elif not collected_data.get('unit_number'):
        next_field = "unit or house number"
    elif not collected_data.get('issue'):
        next_field = "issue"
    elif not collected_data.get('urgency'):
        next_field = "urgency"
    elif not collected_data.get('visit_time'):
        next_field = "visit time"
    else:
        # Intake complete
        lang_data = VOICE_PROMPTS.get(language_code, VOICE_PROMPTS['en'])
        return lang_data['completion']
    
    # Format collected data
    collected_str = "None yet" if not any(collected_data.values()) else "\n".join(
        f"- {k}: {v}" for k, v in collected_data.items() if v
    )
    
    # Map language code to language name for prompt
    language_names = {
        'en': 'English',
        'fa': 'Persian (Farsi)',
        'fr': 'French',
        'zh': 'Mandarin Chinese',
        'hi': 'Hindi'
    }
    
    system_prompt = VOICE_SYSTEM_PROMPT_TEMPLATE.format(
        language=language_names.get(language_code, 'English'),
        collected_data=collected_str,
        next_field=next_field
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
        language_code: Google Cloud language code (e.g., 'en-US', 'fa-IR', 'fr-FR')
    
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
    text_lower = text.lower()
    
    if field_type == 'urgency':
        # Check for urgency keywords (English)
        if any(word in text_lower for word in ['urgent', 'immediate', 'emergency', 'asap', 'right now', 'today']):
            return 'Immediate'
        elif any(word in text_lower for word in ['this week', 'soon', 'quickly', 'week']):
            return 'This week'
        elif any(word in text_lower for word in ['next week', 'couple weeks', 'few weeks']):
            return 'Next few weeks'
        else:
            return 'Planning ahead'
    
    return text.strip()


# Add these functions to voice_handler_v2.py

def get_repeat_customer_prompt(customer_name: str, last_issue: str) -> str:
    """Get greeting for repeat customers."""
    return f"Hi {customer_name}! We have your previous information on file. Your last issue was {last_issue}. Would you like to update anything, or shall we proceed with scheduling?"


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