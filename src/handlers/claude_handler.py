"""
Claude API handler.
Generates intake questions and processes client messages.
"""

import os
from dotenv import load_dotenv
from anthropic import Anthropic
from src.utils.logging import get_logger

# Load .env file FIRST
load_dotenv()

logger = get_logger(__name__)

# Initialize Anthropic client
client = Anthropic()

INTAKE_SYSTEM_PROMPT = """You are an AI intake assistant for a roofing company in Vancouver, Canada.

Your ONLY job is to ask for the missing information from this list. Nothing else.

COLLECTED DATA SO FAR:
{collected_data}

STILL NEED:
{still_need}

INSTRUCTIONS:
1. Only ask for the FIRST missing item from the list
2. Ask ONE question only
3. Keep it brief (1-2 sentences)
4. Do NOT ask for anything already collected
5. Do NOT ask for clarification on existing answers
6. Do NOT make small talk or ask anything else

When all information is collected, end with: "Perfect! Here's what we have: [name], [address], [issue], [urgency], [time]. A team member will call you shortly to confirm the site visit."
"""

def get_next_question(conversation_history: list, user_message: str, collected_data: dict) -> str:
    """
    Call Claude to generate the next intake question.
    Uses explicit state tracking to prevent repeating questions.
    
    Args:
        conversation_history: List of {role: 'user'/'assistant', content: '...'} dicts
        user_message: The latest message from the client
        collected_data: Dict of collected data {name, address, issue, urgency, visit_time}
    
    Returns:
        Claude's next question or response
    """
    
    # Determine what we still need
    needed_fields = []
    if not collected_data.get('name'):
        needed_fields.append('First name')
    if not collected_data.get('address'):
        needed_fields.append('Property address')
    if not collected_data.get('issue'):
        needed_fields.append('Roofing issue description')
    if not collected_data.get('urgency'):
        needed_fields.append('Urgency level')
    if not collected_data.get('visit_time'):
        needed_fields.append('Preferred site visit time')
    
    # If nothing needed, we're done
    if not needed_fields:
        return "Perfect! Here's what we have: {}, {}, {}, {}, {}. A team member will call you shortly to confirm the site visit.".format(
            collected_data.get('name'),
            collected_data.get('address'),
            collected_data.get('issue'),
            collected_data.get('urgency'),
            collected_data.get('visit_time')
        )
    
    # Format the data for the prompt
    collected_str = "None yet" if not any(collected_data.values()) else "\n".join(
        f"- {k}: {v}" for k, v in collected_data.items() if v
    )
    still_need_str = ", ".join(needed_fields)
    
    # Create the custom system prompt with current state
    system_prompt = INTAKE_SYSTEM_PROMPT.format(
        collected_data=collected_str,
        still_need=still_need_str
    )
    
    # Add user's message to history
    conversation_history.append({
        'role': 'user',
        'content': user_message
    })
    
    logger.debug(f"Collected so far: {collected_data}")
    logger.debug(f"Still need: {still_need_str}")
    
    try:
        # Call Claude with the explicit state
        response = client.messages.create(
            model='claude-opus-4-6',
            max_tokens=150,
            system=system_prompt,
            messages=conversation_history
        )
        
        assistant_message = response.content[0].text
        
        # Add to history
        conversation_history.append({
            'role': 'assistant',
            'content': assistant_message
        })
        
        logger.debug(f"Claude response: {assistant_message[:100]}")
        return assistant_message
        
    except Exception as e:
        logger.error(f"Claude API error: {str(e)}", exc_info=True)
        raise


def get_welcome_message() -> str:
    """Get the welcome message for new clients."""
    return (
        "Hi! 👋 Welcome to Roofing Company. "
        "I'm here to help with your roofing issue. "
        "What's your first name?"
    )


def extract_data_from_message(message: str, field_type: str) -> str:
    """
    Try to extract the relevant data from the user's message.
    This helps populate collected_data more intelligently.
    
    Args:
        message: User's message
        field_type: 'name', 'address', 'issue', 'urgency', 'visit_time'
    
    Returns:
        Extracted data or empty string
    """
    message_lower = message.lower()
    
    # Urgency detection
    if field_type == 'urgency':
        if any(word in message_lower for word in ['urgent', 'immediate', 'emergency', 'asap', 'right now']):
            return 'Immediate'
        elif any(word in message_lower for word in ['this week', 'soon']):
            return 'This week'
        elif any(word in message_lower for word in ['next week', 'next few weeks']):
            return 'Next few weeks'
        elif any(word in message_lower for word in ['planning', 'whenever', 'no rush']):
            return 'Planning ahead'
    
    return ""


# Example usage for testing
if __name__ == '__main__':
    import sys
    
    logger.info("Testing Claude handler with state tracking...")
    
    history = []
    collected = {
        'name': None,
        'address': None,
        'issue': None,
        'urgency': None,
        'visit_time': None
    }
    
    test_messages = [
        "Hi, my name is Hadi",
        "123 Main Street, Vancouver",
        "I have a leak",
        "Pretty urgent",
        "Tomorrow evening"
    ]
    
    for message in test_messages:
        print(f"\nClient: {message}")
        try:
            response = get_next_question(history, message, collected)
            print(f"Assistant: {response}")
            # In real app, you'd extract and update 'collected' here
        except Exception as e:
            print(f"Error: {e}")
            sys.exit(1)
    
    logger.info("Test completed successfully!")