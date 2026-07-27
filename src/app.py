"""
RoofBot Flask Application - Phase 2
Handles both text intake AND photo analysis.
"""

import os
from flask import Flask, request
from twilio.rest import Client
from dotenv import load_dotenv

from src.utils.logging import setup_logging, get_logger
from src.handlers.claude_handler import get_next_question, get_welcome_message
from src.handlers.photo_handler import (
    download_photo,
    get_media_type,
    analyze_roof_photo,
    format_photo_analysis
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
logger.info(f"RoofBot Phase 2 initialized with {TWILIO_PHONE_NUMBER}")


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


@app.route('/webhook', methods=['POST'])
def handle_webhook():
    """
    Main webhook handler - handles both text and photo messages.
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
        
        # === HANDLE PHOTOS ===
        if num_media > 0:
            logger.info(f"Received {num_media} photo(s) from {sender}")
            
            for i in range(num_media):
                media_url = request.form.get(f'MediaUrl{i}')
                content_type = request.form.get(f'MediaContentType{i}', 'image/jpeg')
                
                logger.debug(f"Processing photo {i+1}/{num_media}: {content_type}")
                
                try:
                    # Download the photo
                    image_data = download_photo(media_url)
                    media_type = get_media_type(content_type)
                    
                    # Analyze with Claude vision
                    analysis_result = analyze_roof_photo(image_data, media_type)
                    
                    if analysis_result['success']:
                        # Format and send analysis
                        response = format_photo_analysis(analysis_result)
                        logger.info(f"Formatted response length: {len(response)} chars")
                        logger.info(f"FULL RESPONSE:\n{response}")  # ADD THIS LINE
                        logger.debug(f"Response preview: {response[:200]}")  # Log first 200 chars
                        
                        if response and len(response) > 0:
                            send_reply(sender, response, channel)
                        else:
                            logger.error(f"Empty response from photo analysis!")
                            error_msg = "Analysis failed - empty response"
                            send_reply(sender, error_msg, channel)
                        
                        # Log the analysis
                        logger.info(f"✓ Analyzed photo {i+1} for {sender}")
                        logger.debug(f"Issues found: {analysis_result['visible_issues']}")
                    else:
                        # Analysis failed
                        error_msg = "Sorry, I couldn't analyze that photo. Try another one."
                        send_reply(sender, error_msg, channel)
                        logger.error(f"Photo analysis failed: {analysis_result.get('error')}")
                
                except Exception as e:
                    logger.error(f"Photo {i+1} error: {str(e)}", exc_info=True)
                    send_reply(sender, "Error processing photo. Please try again.", channel)
            
            return 'ok', 200
        
        # === HANDLE TEXT ===
        if message_body:
            logger.debug(f"Processing text from {sender}")
            
            # Check if intake is already complete
            if is_intake_complete(collected_data):
                logger.info(f"Intake complete for {sender}, acknowledging")
                ack = "Thanks! We'll be in touch soon. Feel free to send photos of any roof issues."
                send_reply(sender, ack, channel)
                return 'ok', 200
            
            # Extract data from message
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
            
            logger.debug(f"Collected: {collected_data}")
            
            try:
                # Get next question from Claude
                response = get_next_question(conversation_history, message_body, collected_data)
                
                # Update conversation
                updated_history = get_conversation_history(sender)
                update_conversation_history(sender, updated_history)
                
                # Save collected data
                for key, value in collected_data.items():
                    if value:
                        update_collected_data(sender, key, value)
                
                # Check if intake is now complete
                if is_intake_complete(collected_data):
                    logger.info(f"Intake complete for {sender}")
                    response = get_completion_message(collected_data)
                
                send_reply(sender, response, channel)
                logger.info(f"Sent response to {sender}")
                
            except Exception as e:
                logger.error(f"Claude error for {sender}: {str(e)}", exc_info=True)
                error_msg = "Sorry, I hit a snag. Can you try again?"
                send_reply(sender, error_msg, channel)
        
        return 'ok', 200
        
    except Exception as e:
        logger.error(f"Webhook error from {sender}: {str(e)}", exc_info=True)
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


@app.route('/health', methods=['GET'])
def health_check():
    """Health check endpoint."""
    return {'status': 'ok', 'phase': 'Phase 2 - Photo Analysis'}, 200


@app.route('/intake/<phone>', methods=['GET'])
def view_intake(phone: str):
    """View client intake."""
    try:
        return get_client_summary(phone), 200
    except Exception as e:
        return {'error': str(e)}, 500


@app.route('/intakes', methods=['GET'])
def list_intakes():
    """List all active intakes."""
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
    logger.info("Starting RoofBot Phase 2")
    logger.info("Text intake + Photo analysis enabled")
    logger.info("="*60)
    logger.info(f"Twilio: {TWILIO_PHONE_NUMBER}")
    logger.info("="*60)
    
    debug_mode = os.getenv('DEBUG') == 'True'
    app.run(debug=debug_mode, host='0.0.0.0', port=5000)