"""
Voicemail handler - transcribes and auto-processes voicemail into intakes.
"""

import requests
import json
from google.cloud import speech_v1
from anthropic import Anthropic
from src.utils.logging import get_logger
from src.utils.database import (
    get_or_create_customer,
    save_intake,
    get_customer_by_phone
)
from src.utils.email_handler import send_intake_alert
import os
from dotenv import load_dotenv

load_dotenv()
logger = get_logger(__name__)

speech_client = speech_v1.SpeechClient()
anthropic_client = Anthropic()

TWILIO_ACCOUNT_SID = os.getenv('TWILIO_ACCOUNT_SID')
TWILIO_AUTH_TOKEN = os.getenv('TWILIO_AUTH_TOKEN')

VOICEMAIL_EXTRACTION_PROMPT = """You are a professional roofing intake assistant. 

A customer left a voicemail. Extract the following information from their message:

1. **Name** - customer's name (if mentioned)
2. **Postal Code** - their postal code (if mentioned)
3. **Unit/House Number** - unit or house number (if mentioned)
4. **Issue** - what's wrong with their roof
5. **Urgency** - how urgent is it? (Immediate, This week, Next few weeks, Planning ahead)
6. **Visit Time** - when they want someone to visit (if mentioned)

Respond with ONLY a JSON object (no markdown, no code blocks) with these exact keys:
{{
    "name": "extracted name or 'Not provided'",
    "postal_code": "extracted postal code or 'Not provided'",
    "unit_number": "extracted unit/house number or 'Not provided'",
    "issue": "description of the roofing issue",
    "urgency": "Immediate/This week/Next few weeks/Planning ahead",
    "visit_time": "preferred visit time or 'Not provided'"
}}

Voicemail transcription:
{transcription}"""


def transcribe_voicemail(recording_url: str) -> str:
    """Transcribe voicemail recording."""
    try:
        logger.info(f"Transcribing voicemail: {recording_url}")
        
        # Download recording
        response = requests.get(
            recording_url,
            auth=(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN)
        )
        response.raise_for_status()
        audio_content = response.content
        
        # Transcribe
        audio = speech_v1.RecognitionAudio(content=audio_content)
        config = speech_v1.RecognitionConfig(
            encoding=speech_v1.RecognitionConfig.AudioEncoding.LINEAR16,
            sample_rate_hertz=8000,
            language_code='en-US',
        )
        
        response = speech_client.recognize(config=config, audio=audio)
        
        if response.results:
            transcript = response.results[0].alternatives[0].transcript
            logger.info(f"Voicemail transcribed: {transcript[:100]}...")
            return transcript
        else:
            logger.warning("No transcription results for voicemail")
            return ""
    
    except Exception as e:
        logger.error(f"Voicemail transcription error: {e}", exc_info=True)
        return ""


def extract_voicemail_info(transcription: str) -> dict:
    """Use Claude to extract structured info from voicemail."""
    try:
        logger.info("Extracting info from voicemail via Claude...")
        
        prompt = VOICEMAIL_EXTRACTION_PROMPT.format(transcription=transcription)
        
        response = anthropic_client.messages.create(
            model='claude-opus-4-6',
            max_tokens=500,
            messages=[
                {'role': 'user', 'content': prompt}
            ]
        )
        
        response_text = response.content[0].text
        logger.debug(f"Claude response: {response_text}")
        
        # Parse JSON
        # Handle potential markdown formatting
        if '```json' in response_text:
            response_text = response_text.split('```json')[1].split('```')[0]
        elif '```' in response_text:
            response_text = response_text.split('```')[1].split('```')[0]
        
        extracted = json.loads(response_text)
        logger.info(f"Extracted voicemail info: {extracted}")
        return extracted
    
    except Exception as e:
        logger.error(f"Error extracting voicemail info: {e}", exc_info=True)
        return {
            'name': 'Not provided',
            'postal_code': 'Not provided',
            'unit_number': 'Not provided',
            'issue': transcription,
            'urgency': 'This week',
            'visit_time': 'Not provided'
        }


def process_voicemail(caller: str, recording_url: str) -> bool:
    """
    Auto-process voicemail: transcribe → extract → create intake.
    Returns True if successful, False otherwise.
    """
    try:
        logger.info(f"Processing voicemail from {caller}")
        
        # Step 1: Transcribe
        transcription = transcribe_voicemail(recording_url)
        
        if not transcription or len(transcription.strip()) == 0:
            logger.warning(f"Empty voicemail transcription for {caller}")
            return False
        
        # Step 2: Extract info
        info = extract_voicemail_info(transcription)
        
        # Step 3: Create intake
        customer_id = get_or_create_customer(caller, info.get('name'))
        
        intake_id = save_intake(
            customer_id,
            info.get('issue'),
            info.get('urgency'),
            info.get('visit_time'),
            postal_code=info.get('postal_code'),
            unit_number=info.get('unit_number'),
            intake_type='voicemail'
        )
        
        if intake_id:
            # Step 4: Send email alert
            customer = get_customer_by_phone(caller)
            send_intake_alert(customer, {
                'postal_code': info.get('postal_code'),
                'unit_number': info.get('unit_number'),
                'issue': info.get('issue'),
                'urgency': info.get('urgency'),
                'visit_time': info.get('visit_time'),
                'intake_type': 'voicemail'
            })
            
            logger.info(f"✓ Voicemail processed successfully (ID: {intake_id})")
            return True
        else:
            logger.error(f"Failed to save intake for voicemail from {caller}")
            return False
    
    except Exception as e:
        logger.error(f"Voicemail processing error: {e}", exc_info=True)
        return False