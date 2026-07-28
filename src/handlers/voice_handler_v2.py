"""
Voice handler v2 - Recording-based approach.
Client hears question → records response → Claude processes.
Much simpler than real-time streaming!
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

VOICE_SYSTEM_PROMPT = """You are a professional roofing intake assistant having a voice conversation.

You need to collect:
1. Customer's first name
2. Property address (street, city)
3. Roofing issue
4. Urgency (immediate, this week, next few weeks, planning ahead)
5. Preferred visit time

Rules:
- Keep responses SHORT (1 sentence max for voice)
- Ask ONE question at a time
- Be friendly and professional

Collected so far:
{collected_data}

Next, ask for: {next_field}"""


def get_ivr_greeting() -> str:
    """Initial IVR greeting."""
    return "Hello! Welcome to Roofing Company. Press 1 to speak with our AI assistant about your roofing issue, or press 2 to leave a voicemail."


def get_voice_greeting() -> str:
    """Greeting for voice intake."""
    return "Hi! I'm here to help with your roofing issue. What's your first name?"


def get_next_voice_question(conversation_history: list, user_message: str, collected_data: dict) -> str:
    """
    Get Claude's voice question (short, for audio).
    
    Args:
        conversation_history: List of {role, content} dicts
        user_message: User's voice response (transcribed)
        collected_data: Dict of collected fields
    
    Returns:
        Claude's next question (short, for voice)
    """
    
    # Determine what's still needed
    if not collected_data.get('name'):
        next_field = "name"
    elif not collected_data.get('address'):
        next_field = "address"
    elif not collected_data.get('issue'):
        next_field = "issue"
    elif not collected_data.get('urgency'):
        next_field = "urgency"
    elif not collected_data.get('visit_time'):
        next_field = "visit time"
    else:
        # Intake complete
        return "Perfect! We have all the information we need. A specialist will call you within the next hour. Thank you!"
    
    # Format collected data
    collected_str = "None yet" if not any(collected_data.values()) else "\n".join(
        f"- {k}: {v}" for k, v in collected_data.items() if v
    )
    
    system_prompt = VOICE_SYSTEM_PROMPT.format(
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
        
        logger.debug(f"Voice question: {assistant_message[:100]}")
        return assistant_message
    
    except Exception as e:
        logger.error(f"Claude voice error: {e}", exc_info=True)
        raise


def transcribe_voice_recording(recording_url: str) -> str:
    """
    Download and transcribe voice recording from Twilio.
    
    Args:
        recording_url: Twilio recording URL
    
    Returns:
        Transcribed text
    """
    try:
        logger.debug(f"Transcribing: {recording_url}")
        
        # Download recording from Twilio
        response = requests.get(
            recording_url,
            auth=(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN)
        )
        response.raise_for_status()
        
        audio_content = response.content
        logger.debug(f"Downloaded {len(audio_content)} bytes of audio")
        
        # Transcribe with Google Speech-to-Text
        audio = speech_v1.RecognitionAudio(content=audio_content)
        config = speech_v1.RecognitionConfig(
            encoding=speech_v1.RecognitionConfig.AudioEncoding.LINEAR16,  # WAV format
            sample_rate_hertz=8000,  # 8kHz
            language_code="en-US",
        )
        
        response = speech_client.recognize(config=config, audio=audio)
        
        if response.results:
            transcript = response.results[0].alternatives[0].transcript
            logger.info(f"Transcribed: {transcript}")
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
        if any(word in text_lower for word in ['urgent', 'immediate', 'emergency', 'asap', 'right now', 'today']):
            return 'Immediate'
        elif any(word in text_lower for word in ['this week', 'soon', 'quickly']):
            return 'This week'
        elif any(word in text_lower for word in ['next week', 'couple weeks']):
            return 'Next few weeks'
        else:
            return 'Planning ahead'
    
    return text.strip()


if __name__ == '__main__':
    print("Voice handler v2 loaded")