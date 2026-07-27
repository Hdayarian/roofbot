"""
Voice handler for IVR and voice-based client intake.
Handles speech-to-text, Claude conversation, and text-to-speech.
"""

import os
from dotenv import load_dotenv
from google.cloud import speech_v1, texttospeech_v1
from anthropic import Anthropic
from src.utils.logging import get_logger

load_dotenv()
logger = get_logger(__name__)

# Initialize clients
anthropic_client = Anthropic()
speech_client = speech_v1.SpeechClient()
tts_client = texttospeech_v1.TextToSpeechClient()

VOICE_SYSTEM_PROMPT = """You are a professional roofing intake assistant. You're having a voice conversation with a customer.

Your job is to collect:
1. Customer's first name
2. Property address (street, city)
3. Roofing issue description
4. How urgent (immediate, this week, next few weeks, planning ahead)
5. Preferred visit time

Rules for voice conversations:
- Keep responses SHORT (1-2 sentences max)
- Speak naturally, not robotic
- Acknowledge their answer before asking next question
- Ask ONE question at a time
- Be friendly and professional

Current information collected:
{collected_data}

Next, ask for: {next_field}"""


def get_ivr_greeting() -> str:
    """Get the initial IVR greeting."""
    return "Hello! Welcome to [Roofing Company]. Press 1 to speak with our AI assistant about your roofing issue, or press 2 to leave a voicemail."


def get_voice_greeting() -> str:
    """Get greeting for voice intake."""
    return "Hi! I'm here to help with your roofing issue. What's your first name?"


def transcribe_audio(audio_content: bytes) -> str:
    """
    Transcribe audio using Google Cloud Speech-to-Text.
    
    Args:
        audio_content: Audio bytes (WAV/MP3)
    
    Returns:
        Transcribed text
    """
    try:
        logger.debug(f"Transcribing {len(audio_content)} bytes of audio")
        
        audio = speech_v1.RecognitionAudio(content=audio_content)
        config = speech_v1.RecognitionConfig(
            encoding=speech_v1.RecognitionConfig.AudioEncoding.LINEAR16,
            sample_rate_hertz=8000,  # Twilio uses 8kHz
            language_code="en-US",
        )
        
        response = speech_client.recognize(config=config, audio=audio)
        
        if response.results:
            transcript = response.results[0].alternatives[0].transcript
            logger.info(f"Transcribed: {transcript[:100]}")
            return transcript
        else:
            logger.warning("No transcription results")
            return ""
    
    except Exception as e:
        logger.error(f"Transcription error: {e}", exc_info=True)
        raise


def synthesize_speech(text: str, language_code: str = "en-US") -> bytes:
    """
    Convert text to speech using Google Cloud Text-to-Speech.
    
    Args:
        text: Text to synthesize
        language_code: Language code (e.g., 'en-US', 'fa-IR', 'zh-CN')
    
    Returns:
        Audio bytes (MP3)
    """
    try:
        logger.debug(f"Synthesizing: {text[:100]}")
        
        input_text = texttospeech_v1.SynthesisInput(text=text)
        
        voice = texttospeech_v1.VoiceSelectionParams(
            language_code=language_code,
            ssml_gender=texttospeech_v1.SsmlVoiceGender.NEUTRAL,
        )
        
        audio_config = texttospeech_v1.AudioConfig(
            audio_encoding=texttospeech_v1.AudioEncoding.MP3,
        )
        
        response = tts_client.synthesize_speech(
            input=input_text,
            voice=voice,
            audio_config=audio_config,
        )
        
        logger.info(f"Synthesized {len(response.audio_content)} bytes of audio")
        return response.audio_content
    
    except Exception as e:
        logger.error(f"Text-to-speech error: {e}", exc_info=True)
        raise


def get_voice_response(conversation_history: list, user_message: str, collected_data: dict) -> str:
    """
    Get Claude's voice response for intake conversation.
    Keeps responses short for voice.
    
    Args:
        conversation_history: List of {role, content} dicts
        user_message: Latest user input
        collected_data: Dict of collected information
    
    Returns:
        Claude's response (short, for voice)
    """
    
    # Determine what's still needed
    needed = []
    if not collected_data.get('name'):
        needed.append('name')
        next_field = "name"
    elif not collected_data.get('address'):
        needed.append('address')
        next_field = "address"
    elif not collected_data.get('issue'):
        needed.append('issue')
        next_field = "issue"
    elif not collected_data.get('urgency'):
        needed.append('urgency')
        next_field = "urgency"
    elif not collected_data.get('visit_time'):
        needed.append('visit_time')
        next_field = "visit time"
    else:
        # All collected
        return "Perfect! We have all the information we need. A specialist will call you within the next hour to confirm the appointment. Thank you!"
    
    # Format collected data for prompt
    collected_str = "None yet" if not any(collected_data.values()) else "\n".join(
        f"- {k}: {v}" for k, v in collected_data.items() if v
    )
    
    # Create system prompt
    system_prompt = VOICE_SYSTEM_PROMPT.format(
        collected_data=collected_str,
        next_field=next_field
    )
    
    # Add user message to history
    conversation_history.append({
        'role': 'user',
        'content': user_message
    })
    
    try:
        # Call Claude
        response = anthropic_client.messages.create(
            model='claude-opus-4-6',
            max_tokens=100,  # Keep voice responses SHORT
            system=system_prompt,
            messages=conversation_history
        )
        
        assistant_message = response.content[0].text
        
        # Add to history
        conversation_history.append({
            'role': 'assistant',
            'content': assistant_message
        })
        
        logger.debug(f"Claude voice response: {assistant_message[:100]}")
        return assistant_message
    
    except Exception as e:
        logger.error(f"Claude voice API error: {e}", exc_info=True)
        raise


def extract_voice_data(message: str, field_type: str) -> str:
    """
    Extract data from user's voice message.
    
    Args:
        message: User's spoken message
        field_type: Type of field ('name', 'address', 'issue', 'urgency', 'visit_time')
    
    Returns:
        Extracted value
    """
    message_lower = message.lower()
    
    # Urgency detection from voice
    if field_type == 'urgency':
        if any(word in message_lower for word in ['urgent', 'immediate', 'emergency', 'asap', 'right now', 'today']):
            return 'Immediate'
        elif any(word in message_lower for word in ['this week', 'soon', 'quickly']):
            return 'This week'
        elif any(word in message_lower for word in ['next week', 'next few weeks', 'couple weeks']):
            return 'Next few weeks'
        elif any(word in message_lower for word in ['planning', 'whenever', 'no rush', 'eventually']):
            return 'Planning ahead'
    
    return message.strip()


if __name__ == '__main__':
    print("Voice handler loaded successfully")