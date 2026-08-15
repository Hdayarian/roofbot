"""
RoofBot Flask Application - Phase 4
Text intake + Photo analysis + Multilingual Voice IVR + Dashboard.
Database: SQLite with backward JSON compatibility.
"""

import os
import json
from flask import Flask, request, render_template, jsonify, redirect, url_for
from twilio.rest import Client
from twilio.twiml.voice_response import VoiceResponse
from dotenv import load_dotenv
from datetime import datetime
from src.utils.email_handler import send_intake_alert
from src.handlers.voicemail_handler import process_voicemail

from src.utils.logging import setup_logging, get_logger
from src.utils.database import (
    init_database,
    get_or_create_customer,
    get_customer_by_phone,
    get_latest_intake,
    save_intake,
    update_customer_info,
    update_intake_status,
    get_all_intakes,
    get_intake_by_id,
    get_stats,
    save_photo,
    save_call_recording
)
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
    get_language_codes,
    is_customer_returning,
    get_repeat_customer_prompt
)
from src.utils.state_manager import (
    get_conversation_history,
    update_conversation_history,
    get_collected_data,
    update_collected_data,
)
from anthropic import Anthropic

setup_logging()
logger = get_logger(__name__)

load_dotenv()
app = Flask(__name__, template_folder=os.path.join(os.path.dirname(__file__), '..', 'templates'))
# Initialize database
init_database()

TWILIO_ACCOUNT_SID = os.getenv('TWILIO_ACCOUNT_SID')
TWILIO_AUTH_TOKEN = os.getenv('TWILIO_AUTH_TOKEN')
TWILIO_PHONE_NUMBER = os.getenv('TWILIO_PHONE_NUMBER')

if not all([TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_PHONE_NUMBER]):
    logger.error("Missing Twilio credentials")
    raise ValueError("Twilio credentials not configured")

twilio_client = Client(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN)
anthropic_client = Anthropic()
logger.info(f"RoofBot Phase 4 initialized with {TWILIO_PHONE_NUMBER}")


def is_intake_complete(collected_data: dict) -> bool:
    """Check if all required fields are collected."""
    required = ['name', 'postal_code', 'unit_number', 'issue', 'urgency', 'visit_time']
    return all(collected_data.get(field) for field in required)


def get_caller_language(caller: str) -> str:
    """Get caller's selected language."""
    session_file = f"client_states/{caller}_language.txt"
    try:
        with open(session_file, 'r') as f:
            return f.read().strip()
    except:
        return 'en'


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
    """Handle incoming voice call with IVR menu."""
    
    caller = request.form.get('From')
    call_sid = request.form.get('CallSid')
    
    logger.info(f"[VOICE] Incoming call from {caller} (SID: {call_sid})")
    
    try:
        response = VoiceResponse()
        response.say("Hello! Welcome to Roofing Company. Press 1 to speak with our AI assistant about your roofing issue, or press 2 to leave a voicemail.", voice='alice')
        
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
    """Handle IVR menu selection (1 = agent, 2 = voicemail)."""
    
    caller = request.form.get('From')
    digits = request.form.get('Digits')
    
    logger.info(f"[VOICE] Menu selection from {caller}: {digits}")
    
    response = VoiceResponse()
    
    try:
        if digits == '1':
            # Check if repeat customer
            is_returning, customer_info = is_customer_returning(caller)
            
            if is_returning:
                logger.info(f"Repeat customer detected: {caller}")
                # Offer update option
                set_caller_language(caller, 'en')  # Set to English for repeat customer
                last_issue = customer_info['intake']['issue'] if customer_info['intake'] else "a roofing issue"
                greeting = f"Hi {customer_info['customer']['name']}! We have your information on file. Your last issue was {last_issue}. Press 1 to update your information, or press 2 to continue with the same details."
                response.say(greeting, voice='alice')
                response.gather(
                    num_digits=1,
                    action='/voice-repeat-customer',
                    method='POST',
                    timeout=5
                )
            else:
                # New customer - show language menu
                logger.info(f"New customer: {caller}")
                response.say(get_language_menu(), voice='alice')
                response.gather(
                    num_digits=1,
                    action='/voice-language',
                    method='POST',
                    timeout=5
                )
        
        elif digits == '2':
            logger.info(f"Recording voicemail from {caller}")
            response.say("Please leave a message after the beep.", voice='alice')
            response.record(
                action='/voice-voicemail',
                method='POST',
                max_length=60
            )
        
        else:
            response.say("Invalid selection. Please try again.")
            response.redirect('/voice')
        
        return str(response)
    
    except Exception as e:
        logger.error(f"Menu error: {e}", exc_info=True)
        response = VoiceResponse()
        response.say("Sorry, something went wrong.")
        return str(response)


@app.route('/voice-repeat-customer', methods=['POST'])
def handle_repeat_customer():
    """Handle repeat customer's choice (update or continue)."""
    
    caller = request.form.get('From')
    digits = request.form.get('Digits')
    
    logger.info(f"[VOICE] Repeat customer choice from {caller}: {digits}")
    
    response = VoiceResponse()
    
    try:
        if digits == '1':
            # Update information
            logger.info(f"Repeat customer wants to update: {caller}")
            response.say("Okay, let's update your information. What's your first name?", voice='alice')
            response.redirect('/voice-question')
        
        elif digits == '2':
            # Continue with same details - skip intake, just confirm
            logger.info(f"Repeat customer proceeding with existing data: {caller}")
            response.say("Perfect! We'll process your request with your existing information. A specialist will call you within the next hour. Thank you!", voice='alice')
            response.hangup()
        
        else:
            response.say("Invalid selection. Please try again.")
            response.redirect('/voice-menu')
        
        return str(response)
    
    except Exception as e:
        logger.error(f"Repeat customer error: {e}", exc_info=True)
        response.say("Sorry, something went wrong.")
        return str(response)


@app.route('/voice-language', methods=['POST'])
def handle_language_selection():
    """Handle language selection from IVR menu."""
    
    caller = request.form.get('From')
    digits = request.form.get('Digits')
    
    logger.info(f"[VOICE] Language selection from {caller}: {digits}")
    
    response = VoiceResponse()
    
    language_map = {
        '1': 'en',
        '2': 'fa',
        '3': 'fr',
        '4': 'zh',
        '5': 'hi'
    }
    
    language_code = language_map.get(digits, 'en')
    
    try:
        set_caller_language(caller, language_code)
        
        # Clear old state
        state_file = f"client_states/{caller}.json"
        if os.path.exists(state_file):
            os.remove(state_file)
            logger.info(f"Cleared old state for {caller}")
        
        greeting = "Hi! I'm here to help with your roofing issue. What's your first name?"
        logger.info(f"SPEAKING GREETING TO {caller}: {greeting}")
        response.say(greeting, voice='alice')
        response.redirect('/voice-question')
        
        return str(response)
    
    except Exception as e:
        logger.error(f"Language selection error: {e}", exc_info=True)
        response.say("Sorry, something went wrong.")
        return str(response)


@app.route('/voice-question', methods=['POST'])
def handle_voice_question():
    """Play question and record response."""
    
    caller = request.form.get('From')
    language_code = get_caller_language(caller)
    
    logger.info(f"[VOICE] Playing question to {caller} ({language_code})")
    
    response = VoiceResponse()
    
    try:
        conversation_history = get_conversation_history(caller)
        collected_data = {
        'name': None,
        'postal_code': None,
        'unit_number': None,
        'issue': None,
        'urgency': None,
        'visit_time': None
    }
        
        try:
            existing = get_collected_data(caller)
            collected_data.update(existing)
        except:
            pass
        
        question = get_next_voice_question(conversation_history, "", collected_data, language_code)
        
        updated_history = get_conversation_history(caller)
        update_conversation_history(caller, updated_history)
        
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
    """Process recorded voice response."""
    
    caller = request.form.get('From')
    recording_url = request.form.get('RecordingUrl')
    language_code = get_caller_language(caller)
    
    logger.info(f"[VOICE] Recording received from {caller} ({language_code})")
    
    response = VoiceResponse()
    
    try:
        if not recording_url:
            logger.warning(f"No recording URL for {caller}")
            response.say("Sorry, I didn't catch that. Please try again.", voice='alice')
            response.redirect('/voice-question')
            return str(response)
        
        stt_language_code, _ = get_language_codes(language_code)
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
            'postal_code': None,
            'unit_number': None,
            'issue': None,
            'urgency': None,
            'visit_time': None
        }

        try:
            existing = get_collected_data(caller)
            logger.info(f"LOADED from state: {existing}")  # ADD THIS
            collected_data.update(existing)
        except Exception as e:
            logger.error(f"Error loading collected data: {e}")

        logger.info(f"CURRENT collected_data: {collected_data}")  # ADD THIS

        # Extract data
        if not collected_data['name']:
            collected_data['name'] = transcript
            logger.info(f"SET name to: {transcript}")
        elif not collected_data['postal_code']:
            collected_data['postal_code'] = transcript.upper()
            logger.info(f"SET postal_code to: {transcript}")
        elif not collected_data['unit_number']:
            collected_data['unit_number'] = transcript
            logger.info(f"SET unit_number to: {transcript}")
        elif not collected_data['issue']:
            collected_data['issue'] = transcript
            logger.info(f"SET issue to: {transcript}")
        elif not collected_data['urgency']:
            collected_data['urgency'] = extract_voice_field(transcript, 'urgency')
            logger.info(f"SET urgency to: {collected_data['urgency']}")
        elif not collected_data['visit_time']:
            collected_data['visit_time'] = transcript
            logger.info(f"SET visit_time to: {transcript}")

        # Save collected data
        for key, value in collected_data.items():
            if value:
                update_collected_data(caller, key, value)

        logger.info(f"FINAL collected_data before check: {collected_data}")  # ADD THIS
        logger.info(f"is_intake_complete result: {is_intake_complete(collected_data)}")  # ADD THIS
        
        if is_intake_complete(collected_data):
            # Get or create customer
            customer_id = get_or_create_customer(caller, collected_data['name'])
            
            # Save intake to database
            save_intake(
                customer_id,
                collected_data['issue'],
                collected_data['urgency'],
                collected_data['visit_time'],
                postal_code=collected_data['postal_code'],
                unit_number=collected_data['unit_number'],
                intake_type='voice'
            )
            
            # Send email alert
            customer = get_customer_by_phone(caller)
            send_intake_alert(customer, {
                'postal_code': collected_data['postal_code'],
                'unit_number': collected_data['unit_number'],
                'issue': collected_data['issue'],
                'urgency': collected_data['urgency'],
                'visit_time': collected_data['visit_time'],
                'intake_type': 'voice'
            })
            
            # Generate summary via Claude
            summary_prompt = f"""Translate this roofing intake information to clear English and create a brief summary:

Name: {collected_data.get('name')}
Address: {collected_data.get('address')}
Issue: {collected_data.get('issue')}
Urgency: {collected_data.get('urgency')}
Visit Time: {collected_data.get('visit_time')}

Respond with ONLY a brief 2-3 sentence summary in English, suitable for text-to-speech."""
            
            try:
                translation = anthropic_client.messages.create(
                    model='claude-opus-4-6',
                    max_tokens=100,
                    messages=[{'role': 'user', 'content': summary_prompt}]
                )
                summary = translation.content[0].text
            except:
                summary = "Thank you for providing all the information. A specialist will call you within the next hour. Goodbye!"
            
            logger.info(f"SUMMARY FOR {caller}: {summary}")
            response.say(summary, voice='alice')
            response.hangup()
            logger.info(f"[VOICE] Intake complete for {caller}")
            return str(response)
        
        # Get next question
        next_question = get_next_voice_question(conversation_history, transcript, collected_data, language_code)
        
        updated_history = get_conversation_history(caller)
        update_conversation_history(caller, updated_history)
        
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
    """Handle voicemail recording - auto-process."""
    
    caller = request.form.get('From')
    recording_url = request.form.get('RecordingUrl')
    
    logger.info(f"[VOICEMAIL] Received from {caller}: {recording_url}")
    
    response = VoiceResponse()
    response.say("Thank you for your message. We'll get back to you soon.", voice='alice')
    response.hangup()
    
    # Auto-process voicemail in background
    try:
        success = process_voicemail(caller, recording_url)
        if success:
            logger.info(f"✓ Voicemail processed and intake created for {caller}")
        else:
            logger.warning(f"Voicemail processing failed for {caller}")
    except Exception as e:
        logger.error(f"Voicemail processing error: {e}", exc_info=True)
    
    return str(response)

@app.route('/api/send-reminder/<int:intake_id>', methods=['POST'])
def send_reminder(intake_id):
    """Send SMS reminder to customer about their appointment."""
    try:
        data = request.json
        message = data.get('message')
        
        if not message:
            return jsonify({'success': False, 'error': 'Message required'}), 400
        
        # Get intake info
        intake = get_intake_by_id(intake_id)
        if not intake:
            return jsonify({'success': False, 'error': 'Intake not found'}), 404
        
        # Send SMS via Twilio
        twilio_client.messages.create(
            body=message,
            from_=TWILIO_PHONE_NUMBER,
            to=intake['phone']
        )
        
        logger.info(f"✓ Reminder sent to {intake['phone']}")
        return jsonify({'success': True, 'message': f'Reminder sent to {intake["phone"]}'}), 200
    
    except Exception as e:
        logger.error(f"Error sending reminder: {e}", exc_info=True)
        return jsonify({'success': False, 'error': str(e)}), 500


# ============================================================
# SMS / TEXT ROUTES
# ============================================================

@app.route('/webhook', methods=['POST'])
def handle_webhook():
    """Handle SMS/WhatsApp messages."""
    
    sender = request.form.get('From')
    message_body = request.form.get('Body', '').strip()
    num_media = int(request.form.get('NumMedia', 0))
    channel = 'whatsapp' if request.form.get('WaId') else 'sms'
    
    logger.info(f"[{channel.upper()}] {sender}: text={bool(message_body)}, photos={num_media}")
    
    try:
        conversation_history = get_conversation_history(sender)
        collected_data = {
                    'name': None,
                    'postal_code': None,
                    'unit_number': None,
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
            logger.info(f"New SMS client: {sender}")
            welcome = get_welcome_message()
            conversation_history.append({'role': 'assistant', 'content': welcome})
            update_conversation_history(sender, conversation_history)
            send_reply(sender, welcome, channel)
            return 'ok', 200
        
        # Handle photos
        if num_media > 0:
            logger.info(f"Received {num_media} photo(s) from {sender}")
            customer_id = get_or_create_customer(sender)
            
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
                        
                        # Save to database
                        save_photo(customer_id, media_url, analysis_result['analysis'])
                        logger.info(f"✓ Analyzed photo {i+1} for {sender}")
                    else:
                        send_reply(sender, "Sorry, I couldn't analyze that photo. Try another one.", channel)
                
                except Exception as e:
                    logger.error(f"Photo {i+1} error: {str(e)}", exc_info=True)
                    send_reply(sender, "Error processing photo. Please try again.", channel)
            
            return 'ok', 200
        
        # Handle text
        if message_body:
            if is_intake_complete(collected_data):
                send_reply(sender, "Thanks! We'll be in touch soon. Feel free to send photos of any roof issues.", channel)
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
                response_text = get_next_question(conversation_history, message_body, collected_data)
                updated_history = get_conversation_history(sender)
                update_conversation_history(sender, updated_history)
                
                for key, value in collected_data.items():
                    if value:
                        update_collected_data(sender, key, value)
                
                if is_intake_complete(collected_data):
                    # Save to database
                    customer_id = get_or_create_customer(sender, collected_data['name'])
                    # Note: save_intake doesn't have postal_code/unit_number yet
                    # We'll update the function signature
                    intake_id = save_intake(
                        customer_id,
                        collected_data['issue'],
                        collected_data['urgency'],
                        collected_data['visit_time'],
                        postal_code=collected_data['postal_code'],
                        unit_number=collected_data['unit_number'],
                        intake_type='voice'
                    )
                    
                    response_text = f"Perfect! Here's your intake:\nName: {collected_data['name']}\nAddress: {collected_data['address']}\nIssue: {collected_data['issue']}\nUrgency: {collected_data['urgency']}\nVisit: {collected_data['visit_time']}\n\nA team member will contact you shortly!"
                
                send_reply(sender, response_text, channel)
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
# DASHBOARD ROUTES
# ============================================================

@app.route('/dashboard', methods=['GET'])
def dashboard():
    """Main dashboard view."""
    intakes = get_all_intakes(limit=100)
    stats = get_stats()
    
    logger.info(f"Dashboard accessed - {len(intakes)} intakes")
    
    return render_template('dashboard.html', intakes=intakes, stats=stats)


@app.route('/dashboard/intake/<int:intake_id>', methods=['GET'])
def view_intake_detail(intake_id):
    """View detailed intake information."""
    intake = get_intake_by_id(intake_id)
    
    if not intake:
        return jsonify({'error': 'Intake not found'}), 404
    
    logger.info(f"Viewing intake {intake_id}")
    return render_template('intake_detail.html', intake=intake)


@app.route('/api/intake/<int:intake_id>/status', methods=['POST'])
def update_intake_api(intake_id):
    """API endpoint to update intake status."""
    data = request.json
    status = data.get('status')
    notes = data.get('notes')
    
    if update_intake_status(intake_id, status, notes):
        logger.info(f"Updated intake {intake_id} status to {status}")
        return jsonify({'success': True, 'message': f'Intake {intake_id} updated'}), 200
    else:
        return jsonify({'success': False, 'error': 'Failed to update'}), 500


@app.route('/api/stats', methods=['GET'])
def get_stats_api():
    """API endpoint for dashboard stats."""
    stats = get_stats()
    return jsonify(stats), 200


@app.route('/api/intakes', methods=['GET'])
def get_intakes_api():
    """API endpoint for intakes list."""
    limit = request.args.get('limit', 50, type=int)
    intakes = get_all_intakes(limit=limit)
    return jsonify([dict(i) for i in intakes]), 200


# ============================================================
# HEALTH & HEALTH CHECK
# ============================================================

@app.route('/health', methods=['GET'])
def health_check():
    return {'status': 'ok', 'phase': 'Phase 4 - Dashboard & Backend'}, 200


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
    logger.info("Starting RoofBot Phase 4")
    logger.info("Dashboard + Database + Multilingual Voice IVR")
    logger.info("="*60)
    logger.info(f"Twilio: {TWILIO_PHONE_NUMBER}")
    logger.info(f"Dashboard: http://localhost:5000/dashboard")
    logger.info("="*60)
    
    debug_mode = os.getenv('DEBUG') == 'True'
    app.run(debug=debug_mode, host='0.0.0.0', port=5000)