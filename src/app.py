"""
RoofBot Flask Application - Phase 3.1
Text intake + Photo analysis + Voice IVR system.
"""

import os
from flask import Flask, request
from twilio.rest import Client
from twilio.twiml.voice_response import VoiceResponse
from dotenv import load_dotenv

from src.utils.logging import setup_logging, get_logger
from src.handlers.claude_handler import get_next_question, get_welcome_message
from src.handlers.photo_handler import (
    download_photo,
    get_media_type,
    analyze_roof_photo,
    format_photo_analysis
)
from src.handlers.voice_handler import (
    get_ivr_greeting,
    get_voice_greeting,
    get_voice_response,
    extract_voice_data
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
logger.info(f"RoofBot Phase 3 initialized with {TWILIO_PHONE_NUMBER}")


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


# ============================================================
# VOICE / IVR ROUTES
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
        
        # Initial greeting
        response.say(get_ivr_greeting(), voice='alice')
        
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
            # Voice agent intake
            logger.info(f"Routing {caller} to voice agent")
            response.say(get_voice_greeting(), voice='alice')
            response.redirect('/voice-intake')
        
        elif digits == '2':
            # Voicemail
            logger.info(f"Recording voicemail from {caller}")
            response.say("Please leave a message after the beep. We'll get back to you soon.", voice='alice')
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


@app.route('/voice-intake', methods=['POST'])
def handle_voice_intake():
    """
    Handle voice-based intake conversation.
    This is a simplified version - real implementation would use Media Streams.
    """
    
    caller = request.form.get('From')
    logger.info(f"[VOICE] Starting voice intake with {caller}")
    
    response = VoiceResponse()
    
    # For Phase 3.1, we'll use gather + say for basic voice flow
    # Real implementation would use WebSocket Media Streams for true real-time
    
    try:
        # Load conversation history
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
        
        # If intake complete, thank them
        if is_intake_complete(collected_data):
            response.say("Thank you for providing that information. A specialist will call you soon.", voice='alice')
            response.hangup()
            return str(response)
        
        # Get next question from Claude
        next_question = get_voice_response(conversation_history, "", collected_data)
        
        # Speak the question and gather response
        response.say(next_question, voice='alice')
        response.gather(
            num_digits=1 if "press" in next_question.lower() else None,
            action='/voice-response',
            method='POST',
            timeout=10,
            speech_timeout='auto',
            speech_model='numbers_and_commands'
        )
        
        return str(response)
    
    except Exception as e:
        logger.error(f"Voice intake error: {e}", exc_info=True)
        response.say("Sorry, I couldn't process that. Please try again.")
        return str(response)


@app.route('/voice-response', methods=['POST'])
def handle_voice_response():
    """
    Handle user's voice response during intake.
    """
    
    caller = request.form.get('From')
    speech_result = request.form.get('SpeechResult')
    
    logger.info(f"[VOICE] Response from {caller}: {speech_result}")
    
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
        
        # Extract data
        if not collected_data['name']:
            collected_data['name'] = speech_result
        elif not collected_data['address']:
            collected_data['address'] = speech_result
        elif not collected_data['issue']:
            collected_data['issue'] = speech_result
        elif not collected_data['urgency']:
            collected_data['urgency'] = extract_voice_data(speech_result, 'urgency')
        elif not collected_data['visit_time']:
            collected_data['visit_time'] = speech_result
        
        # Save collected data
        for key, value in collected_data.items():
            if value:
                update_collected_data(caller, key, value)
        
        # Get next question
        next_question = get_voice_response(conversation_history, speech_result, collected_data)
        
        # If intake complete
        if is_intake_complete(collected_data):
            response.say("Perfect! We have all the information we need. A specialist will call you within the next hour.", voice='alice')
            response.hangup()
            return str(response)
        
        # Continue conversation
        response.say(next_question, voice='alice')
        response.gather(
            num_digits=1 if "press" in next_question.lower() else None,
            action='/voice-response',
            method='POST',
            timeout=10,
            speech_timeout='auto',
            speech_model='numbers_and_commands'
        )
        
        return str(response)
    
    except Exception as e:
        logger.error(f"Response handler error: {e}", exc_info=True)
        response.say("Sorry, I couldn't process that. Please try again.")
        return str(response)


@app.route('/voice-voicemail', methods=['POST'])
def handle_voice_voicemail():
    """
    Handle voicemail recording.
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
# SMS / TEXT ROUTES (EXISTING)
# ============================================================

@app.route('/webhook', methods=['POST'])
def handle_webhook():
    """
    Handle SMS/WhatsApp messages (unchanged from Phase 2).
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
    return {'status': 'ok', 'phase': 'Phase 3 - Voice IVR'}, 200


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
    logger.info("Starting RoofBot Phase 3.1")
    logger.info("Voice IVR + SMS + Photo Analysis")
    logger.info("="*60)
    logger.info(f"Twilio: {TWILIO_PHONE_NUMBER}")
    logger.info("="*60)
    
    debug_mode = os.getenv('DEBUG') == 'True'
    app.run(debug=debug_mode, host='0.0.0.0', port=5000)