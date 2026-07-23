"""
RoofBot Flask Application
Main entry point for the AI-powered intake system.
Receives messages from Twilio, processes them with Claude, and sends replies.
"""

import os
from flask import Flask, request
from twilio.rest import Client
from dotenv import load_dotenv

# Import local modules
from src.utils.logging import setup_logging, get_logger
from src.handlers.claude_handler import get_next_question, get_welcome_message, extract_data_from_message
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

# Setup logging FIRST
setup_logging()
logger = get_logger(__name__)

# Load environment variables
load_dotenv()
logger.info("Loading environment variables...")

# Initialize Flask app
app = Flask(__name__)
logger.info("Flask app initialized")

# Twilio credentials
TWILIO_ACCOUNT_SID = os.getenv('TWILIO_ACCOUNT_SID')
TWILIO_AUTH_TOKEN = os.getenv('TWILIO_AUTH_TOKEN')
TWILIO_PHONE_NUMBER = os.getenv('TWILIO_PHONE_NUMBER')

if not all([TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_PHONE_NUMBER]):
    logger.error("Missing Twilio credentials in .env file")
    raise ValueError("Twilio credentials not configured")

# Initialize Twilio client
twilio_client = Client(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN)
logger.info(f"Twilio initialized with phone: {TWILIO_PHONE_NUMBER}")


@app.route('/webhook', methods=['POST'])
def handle_webhook():
    """
    Main webhook handler with explicit state tracking.
    """
    
    sender = request.form.get('From')
    message_body = request.form.get('Body', '').strip()
    num_media = int(request.form.get('NumMedia', 0))
    channel = detect_channel(request)
    
    logger.info(f"[{channel.upper()}] Message from {sender}")
    logger.debug(f"Message: {message_body}")
    
    try:
        # Load conversation history and collected data
        conversation_history = get_conversation_history(sender)
        collected_data = {
            'name': None,
            'address': None,
            'issue': None,
            'urgency': None,
            'visit_time': None
        }
        
        # Try to load existing collected data
        try:
            existing = get_collected_data(sender)
            collected_data.update(existing)
        except:
            pass
        
        # Welcome new clients
        if len(conversation_history) == 0:
            logger.info(f"New client: {sender}")
            welcome = get_welcome_message()
            conversation_history.append({
                'role': 'assistant',
                'content': welcome
            })
            update_conversation_history(sender, conversation_history)
            send_reply(sender, welcome, channel)
            return 'ok', 200
        
        # Process the message
        if message_body:
            logger.debug(f"Processing message from {sender}")
            
            try:
                # Try to extract data from the message
                if not collected_data['name'] and message_body:
                    collected_data['name'] = message_body.strip()
                elif not collected_data['address'] and message_body:
                    collected_data['address'] = message_body.strip()
                elif not collected_data['issue'] and message_body:
                    collected_data['issue'] = message_body.strip()
                elif not collected_data['urgency']:
                    urgency = extract_data_from_message(message_body, 'urgency')
                    if urgency:
                        collected_data['urgency'] = urgency
                    else:
                        collected_data['urgency'] = message_body.strip()
                elif not collected_data['visit_time'] and message_body:
                    collected_data['visit_time'] = message_body.strip()
                
                logger.debug(f"Collected data so far: {collected_data}")
                
                # Call Claude with current collected data
                response = get_next_question(
                    conversation_history,
                    message_body,
                    collected_data
                )
                
                # Update history and collected data
                updated_history = get_conversation_history(sender)
                update_conversation_history(sender, updated_history)
                
                # Save collected data
                for key, value in collected_data.items():
                    if value:
                        update_collected_data(sender, key, value)
                
                # Send response
                send_reply(sender, response, channel)
                logger.info(f"Sent response to {sender}")
                
            except Exception as e:
                logger.error(f"Claude error for {sender}: {str(e)}", exc_info=True)
                error_msg = "Sorry, I hit a snag. Can you try that again?"
                send_reply(sender, error_msg, channel)
        
        return 'ok', 200
        
    except Exception as e:
        logger.error(f"Webhook error from {sender}: {str(e)}", exc_info=True)
        return 'error', 500


def detect_channel(req) -> str:
    """Detect channel (WhatsApp or SMS)."""
    if req.form.get('WaId'):
        return 'whatsapp'
    else:
        return 'sms'


def send_reply(phone: str, message: str, channel: str):
    """Send reply via Twilio."""
    try:
        twilio_client.messages.create(
            body=message,
            from_=TWILIO_PHONE_NUMBER,
            to=phone
        )
        logger.info(f"✓ Sent to {phone} via {channel}")
    except Exception as e:
        logger.error(f"Failed to send to {phone}: {str(e)}", exc_info=True)


@app.route('/health', methods=['GET'])
def health_check():
    """Health check endpoint."""
    logger.debug("Health check requested")
    return {'status': 'ok', 'message': 'RoofBot is running'}, 200


@app.route('/intake/<phone>', methods=['GET'])
def view_intake(phone: str):
    """View a client's intake."""
    try:
        summary = get_client_summary(phone)
        return summary, 200
    except Exception as e:
        logger.error(f"Error viewing intake: {str(e)}")
        return {'error': str(e)}, 500


@app.route('/intakes', methods=['GET'])
def list_intakes():
    """List all active intakes."""
    try:
        clients = get_all_clients()
        summaries = [get_client_summary(phone) for phone in clients]
        return {'count': len(clients), 'clients': summaries}, 200
    except Exception as e:
        logger.error(f"Error listing intakes: {str(e)}")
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
    logger.info("Starting RoofBot Flask Server")
    logger.info("="*60)
    logger.info(f"Environment: {os.getenv('FLASK_ENV', 'development')}")
    logger.info(f"Debug mode: {os.getenv('DEBUG', 'False')}")
    logger.info(f"Twilio phone: {TWILIO_PHONE_NUMBER}")
    logger.info("Listening for incoming messages...")
    logger.info("="*60)
    
    debug_mode = os.getenv('DEBUG') == 'True'
    app.run(debug=debug_mode, host='0.0.0.0', port=5000)