"""
RoofBot Flask Application - Phase 3.2
Text intake + Photo analysis + Multilingual Voice IVR system.
Languages: English, Persian, French, Mandarin, Hindi
"""

import os
from flask import Flask, request
from twilio.rest import Client
from twilio.twiml.voice_response import VoiceResponse
from dotenv import load_dotenv
from anthropic import Anthropic

from src.utils.logging import setup_logging, get_logger
from src.handlers.claude_handler import get_next_question, get_welcome_message
from src.handlers.photo_handler import (
    download_photo,
    get_media_type,
    analyze_roof_photo,
    format_photo_analysis
)
from src.handlers.voice_handler_v2 import (
    get_language_menu,
    get_voice_greeting,
    get_next_voice_question,
    transcribe_voice_recording,
    extract_voice_field,
    get_language_codes
)
from src.utils.state_manager import (
    load_conversation,
    save_conversation,
    get_conversation_history,
    update_conversation_history,
    get_collected_data,
    update_collected_data,
    get_all_clients,
    get_client_summary
)


anthropic_client = Anthropic()

setup_logging()
logger = get_logger(__name__)

load_dotenv()
app = Flask(__name__)

TWILIO_ACCOUNT_SID = os.getenv('TWILIO_ACCOUNT_SID')
TWILIO_AUTH_TOKEN = os.getenv('TWILIO_AUTH_TOKEN')
TWILIO_PHONE_NUMBER = os.getenv('TWILIO_PHONE_NUMBER')

if not all([TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_PHONE_NUMBER]):
    logger.error("Missing Twilio credentials")
    raise ValueError("Twilio credentials not configured")

twilio_client = Client(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN)
logger.info(f"RoofBot Phase 3.2 initialized with {TWILIO_PHONE_NUMBER}")


def is_intake_complete(collected_data: dict) -> bool:
    """Check if all required fields are collected."""
    required = ['name', 'address', 'issue', 'urgency', 'visit_time']
    return all(collected_data.get(field) for field in required)


def get_completion_message(collected_data: dict) -> str:
    """Generate the completion message."""
    return (
        f"Perfect! Here's what we have:\n"
        f"Name: {collected_data.get('name')}\n"
        f"Address: {collected_data.get('address')}\n"
        f"Issue: {collected_data.get('issue')}\n"
        f"Urgency: {collected_data.get('urgency')}\n"
        f"Preferred visit: {collected_data.get('visit_time')}\n\n"
        f"A team member will call you shortly to confirm. Thanks!"
    )


def get_caller_language(caller: str) -> str:
    """Get caller's selected language."""
    session_file = f"client_states/{caller}_language.txt"
    try:
        with open(session_file, 'r') as f:
            return f.read().strip()
    except:
        return 'en'  # Default to English


def set_caller_language(caller: str, language_code: str):
    """Store caller's language choice."""
    session_file = f"client_states/{caller}_language.txt"
    with open(session_file, 'w') as f:
        f.write(language_code)
    logger.info(f"Set language to {language_code} for {caller}")


# ============================================================
# VOICE / IVR ROUTES - MULTILINGUAL
# ============================================================

@app.route('/voice', methods=['POST'])
def handle_incoming_call():
    """
    Handle incoming voice call with IVR menu.
    """
    
    caller = request.form.get('From')
    call_sid = request.form.get('CallSid')
    
    logger.info(f"[VOICE] Incoming call from {caller} (SID: {call_sid})")
    
    try:
        # Create TwiML response with IVR menu
        response = VoiceResponse()
        
        # Initial greeting (English only for menu)
        response.say("Hello! Welcome to Roofing Company. Press 1 to speak with our AI assistant about your roofing issue, or press 2 to leave a voicemail.", voice='alice')
        
        # Gather DTMF input (menu)
        gather = response.gather(
            num_digits=1,
            action='/voice-menu',
            method='POST',
            timeout=5
        )
        
        return str(response)
    
    except Exception as e:
        logger.error(f"Voice call error: {e}", exc_info=True)
        response = VoiceResponse()
        response.say("Sorry, something went wrong. Please try again later.")
        return str(response)


@app.route('/voice-menu', methods=['POST'])
def handle_voice_menu():
    """
    Handle IVR menu selection (1 = agent, 2 = voicemail).
    """
    
    caller = request.form.get('From')
    digits = request.form.get('Digits')
    
    logger.info(f"[VOICE] Menu selection from {caller}: {digits}")
    
    response = VoiceResponse()
    
    try:
        if digits == '1':
            # Show language selection menu
            logger.info(f"Routing {caller} to language selection")
            response.say(get_language_menu(), voice='alice')
            response.gather(
                num_digits=1,
                action='/voice-language',
                method='POST',
                timeout=5
            )
        
        elif digits == '2':
            # Voicemail
            logger.info(f"Recording voicemail from {caller}")
            response.say("Please leave a message after the beep.", voice='alice')
            response.record(
                action='/voice-voicemail',
                method='POST',
                max_length=60
            )
        
        else:
            # Invalid input
            response.say("Invalid selection. Please try again.")
            response.redirect('/voice')
        
        return str(response)
    
    except Exception as e:
        logger.error(f"Menu error: {e}", exc_info=True)
        response = VoiceResponse()
        response.say("Sorry, something went wrong.")
        return str(response)


@app.route('/voice-language', methods=['POST'])
def handle_language_selection():
    """
    Handle language selection from IVR menu.
    Store language for backend processing (Claude will use it).
    But always speak English via voice (Twilio limitation).
    """
    
    caller = request.form.get('From')
    digits = request.form.get('Digits')
    
    logger.info(f"[VOICE] Language selection from {caller}: {digits}")
    
    response = VoiceResponse()
    
    # Map digit to language code
    language_map = {
        '1': 'en',
        '2': 'fa',
        '3': 'fr',
        '4': 'zh',
        '5': 'hi'
    }
    
    language_code = language_map.get(digits, 'en')
    
    try:
        # Store language choice
        set_caller_language(caller, language_code)
        
        # Clear old state
        state_file = f"client_states/{caller}.json"
        if os.path.exists(state_file):
            os.remove(state_file)
            logger.info(f"Cleared old state for {caller}")
        
        # ALWAYS speak in English (Twilio limitation)
        # But Claude will process in their selected language
        greeting = "Hi! I'm here to help with your roofing issue. What's your first name?"

        logger.info(f"SPEAKING GREETING TO {caller}: {greeting}")  # ADD THIS


        response.say(greeting, voice='alice')
        response.redirect('/voice-question')
        
        logger.info(f"Language set to {language_code}, but speaking English")
        return str(response)
    
    except Exception as e:
        logger.error(f"Language selection error: {e}", exc_info=True)
        response.say("Sorry, something went wrong.")
        return str(response)


@app.route('/voice-question', methods=['POST'])
def handle_voice_question():
    """
    Play question in English and record response.
    Claude will process response in caller's selected language.
    """
    
    caller = request.form.get('From')
    language_code = get_caller_language(caller)
    
    logger.info(f"[VOICE] Playing question to {caller} ({language_code})")
    
    response = VoiceResponse()
    
    try:
        # Load state
        conversation_history = get_conversation_history(caller)
        collected_data = {
            'name': None,
            'address': None,
            'issue': None,
            'urgency': None,
            'visit_time': None
        }
        
        try:
            existing = get_collected_data(caller)
            collected_data.update(existing)
        except:
            pass
        
        # Get next question (Claude will generate in their language, but we speak in English)
        question = get_next_voice_question(conversation_history, "", collected_data, language_code)


        logger.info(f"SPEAKING TO {caller}: {question}")  # ADD THIS LINE
        # Extract English version of question
        # For now, just use a generic English question
        # english_question = "Can you please provide the next piece of information?"
        
        # Save history
        updated_history = get_conversation_history(caller)
        update_conversation_history(caller, updated_history)
        
        # ALWAYS speak in English
        response.say(question, voice='alice')
        response.record(
            action='/voice-record',
            method='POST',
            max_length=20,
            finish_on_key='#'
        )
        
        return str(response)
    
    except Exception as e:
        logger.error(f"Voice question error: {e}", exc_info=True)
        response.say("Sorry, something went wrong. Please hang up and try again.")
        response.hangup()
        return str(response)


@app.route('/voice-record', methods=['POST'])
def handle_voice_record():
    """
    Process recorded voice response.
    Transcribe → Process with Claude → Play next question or completion.
    """
    
    caller = request.form.get('From')
    recording_url = request.form.get('RecordingUrl')
    language_code = get_caller_language(caller)
    
    logger.info(f"[VOICE] Recording received from {caller} ({language_code})")
    
    response = VoiceResponse()
    
    try:
        # Check if we got a recording
        if not recording_url:
            logger.warning(f"No recording URL for {caller}")
            response.say("Sorry, I didn't catch that. Please try again.", voice='alice')
            response.redirect('/voice-question')
            return str(response)
        
        # Get language-specific speech-to-text code
        stt_language_code, _ = get_language_codes(language_code)
        
        # Transcribe the recording in caller's language
        transcript = transcribe_voice_recording(recording_url, stt_language_code)
        
        if not transcript or len(transcript.strip()) == 0:
            logger.warning(f"Empty transcription for {caller}")
            response.say("Sorry, I couldn't understand that. Please try again.", voice='alice')
            response.redirect('/voice-question')
            return str(response)
        
        logger.info(f"Transcribed ({language_code}): {transcript}")
        
        # Load state
        conversation_history = get_conversation_history(caller)
        collected_data = {
            'name': None,
            'address': None,
            'issue': None,
            'urgency': None,
            'visit_time': None
        }
        
        try:
            existing = get_collected_data(caller)
            collected_data.update(existing)
        except:
            pass
        
        # Extract data from transcript
        if not collected_data['name']:
            collected_data['name'] = transcript
        elif not collected_data['address']:
            collected_data['address'] = transcript
        elif not collected_data['issue']:
            collected_data['issue'] = transcript
        elif not collected_data['urgency']:
            collected_data['urgency'] = extract_voice_field(transcript, 'urgency')
        elif not collected_data['visit_time']:
            collected_data['visit_time'] = transcript
        
        # Save collected data
        for key, value in collected_data.items():
            if value:
                update_collected_data(caller, key, value)
        
        # Check if intake complete
       # Check if intake complete
        # Check if intake complete
        if is_intake_complete(collected_data):
            # Have Claude translate/summarize the data to English
            summary_prompt = f"""Translate this roofing intake information to clear English and create a brief summary:

        Name: {collected_data.get('name')}
        Address: {collected_data.get('address')}
        Issue: {collected_data.get('issue')}
        Urgency: {collected_data.get('urgency')}
        Visit Time: {collected_data.get('visit_time')}

        Respond with ONLY a brief 2-3 sentence summary in English, suitable for text-to-speech. 
        Make it sound natural and professional."""
            
            try:
                # Call Claude to translate
                translation = anthropic_client.messages.create(
                    model='claude-opus-4-6',
                    max_tokens=100,
                    messages=[
                        {'role': 'user', 'content': summary_prompt}
                    ]
                )
                
                summary = translation.content[0].text
            except:
                # Fallback if translation fails
                summary = "Thank you for providing all the information. A specialist will call you within the next hour to confirm. Goodbye!"
            
            logger.info(f"SUMMARY FOR {caller}: {summary}")
            response.say(summary, voice='alice')
            response.hangup()
            logger.info(f"[VOICE] Intake complete for {caller}")
            return str(response)
        
        # Get next question in caller's language
        next_question = get_next_voice_question(conversation_history, transcript, collected_data, language_code)
        
        # Save updated history
        updated_history = get_conversation_history(caller)
        update_conversation_history(caller, updated_history)
        
        # Play next question and record
        response.say(next_question, voice='alice')
        response.record(
            action='/voice-record',
            method='POST',
            max_length=20,
            finish_on_key='#'
        )
        
        return str(response)
    
    except Exception as e:
        logger.error(f"Recording handler error: {e}", exc_info=True)
        response.say("Sorry, something went wrong. Please hang up and try again.")
        response.hangup()
        return str(response)


@app.route('/voice-voicemail', methods=['POST'])
def handle_voice_voicemail():
    """
    Handle voicemail recording.
    TODO: Download and transcribe voicemail
    """
    
    caller = request.form.get('From')
    recording_url = request.form.get('RecordingUrl')
    
    logger.info(f"[VOICEMAIL] Received from {caller}: {recording_url}")
    
    response = VoiceResponse()
    response.say("Thank you for your message. We'll get back to you soon.", voice='alice')
    response.hangup()
    
    # TODO: Download and transcribe voicemail
    # TODO: Process like text intake
    
    return str(response)


# ============================================================
# SMS / TEXT ROUTES (UNCHANGED FROM PHASE 2)
# ============================================================

@app.route('/webhook', methods=['POST'])
def handle_webhook():
    """
    Handle SMS/WhatsApp messages.
    """
    
    sender = request.form.get('From')
    message_body = request.form.get('Body', '').strip()
    num_media = int(request.form.get('NumMedia', 0))
    channel = 'whatsapp' if request.form.get('WaId') else 'sms'
    
    logger.info(f"[{channel.upper()}] {sender}: text={bool(message_body)}, photos={num_media}")
    
    try:
        # Load state
        conversation_history = get_conversation_history(sender)
        collected_data = {
            'name': None,
            'address': None,
            'issue': None,
            'urgency': None,
            'visit_time': None
        }
        
        try:
            existing = get_collected_data(sender)
            collected_data.update(existing)
        except:
            pass
        
        # Welcome new clients
        if len(conversation_history) == 0:
            logger.info(f"New client: {sender}")
            welcome = get_welcome_message()
            conversation_history.append({'role': 'assistant', 'content': welcome})
            update_conversation_history(sender, conversation_history)
            send_reply(sender, welcome, channel)
            return 'ok', 200
        
        # Handle photos
        if num_media > 0:
            logger.info(f"Received {num_media} photo(s) from {sender}")
            
            for i in range(num_media):
                media_url = request.form.get(f'MediaUrl{i}')
                content_type = request.form.get(f'MediaContentType{i}', 'image/jpeg')
                
                try:
                    image_data = download_photo(media_url)
                    media_type = get_media_type(content_type)
                    analysis_result = analyze_roof_photo(image_data, media_type)
                    
                    if analysis_result['success']:
                        response = format_photo_analysis(analysis_result)
                        send_reply(sender, response, channel)
                        logger.info(f"✓ Analyzed photo {i+1} for {sender}")
                    else:
                        error_msg = "Sorry, I couldn't analyze that photo. Try another one."
                        send_reply(sender, error_msg, channel)
                
                except Exception as e:
                    logger.error(f"Photo {i+1} error: {str(e)}", exc_info=True)
                    send_reply(sender, "Error processing photo. Please try again.", channel)
            
            return 'ok', 200
        
        # Handle text
        if message_body:
            if is_intake_complete(collected_data):
                ack = "Thanks! We'll be in touch soon. Feel free to send photos of any roof issues."
                send_reply(sender, ack, channel)
                return 'ok', 200
            
            # Extract data
            if not collected_data['name']:
                collected_data['name'] = message_body
            elif not collected_data['address']:
                collected_data['address'] = message_body
            elif not collected_data['issue']:
                collected_data['issue'] = message_body
            elif not collected_data['urgency']:
                collected_data['urgency'] = message_body
            elif not collected_data['visit_time']:
                collected_data['visit_time'] = message_body
            
            try:
                response = get_next_question(conversation_history, message_body, collected_data)
                updated_history = get_conversation_history(sender)
                update_conversation_history(sender, updated_history)
                
                for key, value in collected_data.items():
                    if value:
                        update_collected_data(sender, key, value)
                
                if is_intake_complete(collected_data):
                    response = get_completion_message(collected_data)
                
                send_reply(sender, response, channel)
                logger.info(f"Sent response to {sender}")
            
            except Exception as e:
                logger.error(f"Claude error: {str(e)}", exc_info=True)
                send_reply(sender, "Sorry, I hit a snag. Can you try again?", channel)
        
        return 'ok', 200
    
    except Exception as e:
        logger.error(f"Webhook error: {str(e)}", exc_info=True)
        return 'error', 500


def send_reply(phone: str, message: str, channel: str):
    """Send reply via Twilio."""
    try:
        twilio_client.messages.create(
            body=message,
            from_=TWILIO_PHONE_NUMBER,
            to=phone
        )
        logger.info(f"✓ Sent to {phone}")
    except Exception as e:
        logger.error(f"Failed to send: {e}", exc_info=True)


# ============================================================
# HEALTH & DASHBOARD ROUTES
# ============================================================

@app.route('/health', methods=['GET'])
def health_check():
    return {'status': 'ok', 'phase': 'Phase 3.2 - Multilingual Voice IVR'}, 200


@app.route('/intake/<phone>', methods=['GET'])
def view_intake(phone: str):
    try:
        return get_client_summary(phone), 200
    except Exception as e:
        return {'error': str(e)}, 500


@app.route('/intakes', methods=['GET'])
def list_intakes():
    try:
        clients = get_all_clients()
        return {'count': len(clients), 'clients': [get_client_summary(p) for p in clients]}, 200
    except Exception as e:
        return {'error': str(e)}, 500


@app.errorhandler(404)
def not_found(error):
    logger.warning(f"404 error: {request.url}")
    return {'error': 'Endpoint not found'}, 404


@app.errorhandler(500)
def server_error(error):
    logger.error(f"500 error: {str(error)}", exc_info=True)
    return {'error': 'Internal server error'}, 500


if __name__ == '__main__':
    logger.info("="*60)
    logger.info("Starting RoofBot Phase 3.2")
    logger.info("Multilingual Voice IVR + SMS + Photo Analysis")
    logger.info("Languages: English, Persian, French, Mandarin, Hindi")
    logger.info("="*60)
    logger.info(f"Twilio: {TWILIO_PHONE_NUMBER}")
    logger.info("="*60)
    
    debug_mode = os.getenv('DEBUG') == 'True'
    app.run(debug=debug_mode, host='0.0.0.0', port=5000)