"""
Claude API handler.
Generates intake questions and processes client messages.
Field order and prompt wording come from config/industry.json and
config/prompts.json - see CUSTOMIZE.md.
"""

import os
from dotenv import load_dotenv
from anthropic import Anthropic
from src.utils.logging import get_logger
from src.utils.config_loader import (
    get_field_keys,
    get_field,
    format_prompt,
    extract_urgency_from_text,
)

# Load .env file FIRST
load_dotenv()

logger = get_logger(__name__)

# Initialize Anthropic client
client = Anthropic()


def get_next_question(conversation_history: list, user_message: str, collected_data: dict) -> str:
    """
    Call Claude to generate the next intake question.
    Uses explicit state tracking to prevent repeating questions.

    Args:
        conversation_history: List of {role: 'user'/'assistant', content: '...'} dicts
        user_message: The latest message from the client
        collected_data: Dict of collected data, keyed by config/industry.json field keys

    Returns:
        Claude's next question or response
    """

    # Determine what we still need, in the order defined by config/industry.json
    needed_fields = [
        get_field(key)['label'].capitalize()
        for key in get_field_keys()
        if not collected_data.get(key)
    ]

    # If nothing needed, we're done
    if not needed_fields:
        return format_prompt(
            'intake_complete_message',
            name=collected_data.get('name'),
            postal_code=collected_data.get('postal_code'),
            issue=collected_data.get('issue'),
            urgency=collected_data.get('urgency'),
            visit_time=collected_data.get('visit_time'),
        )

    # Format the data for the prompt
    collected_str = "None yet" if not any(collected_data.values()) else "\n".join(
        f"- {k}: {v}" for k, v in collected_data.items() if v
    )
    still_need_str = ", ".join(needed_fields)

    # Create the custom system prompt with current state
    system_prompt = format_prompt(
        'intake_system_prompt',
        collected_data=collected_str,
        still_need=still_need_str,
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
    return format_prompt('welcome_message')


def extract_data_from_message(message: str, field_type: str) -> str:
    """
    Try to extract the relevant data from the user's message.
    This helps populate collected_data more intelligently.

    Args:
        message: User's message
        field_type: one of the field keys from config/industry.json

    Returns:
        Extracted data or empty string
    """
    if field_type == 'urgency':
        return extract_urgency_from_text(message)

    return ""


# Example usage for testing
if __name__ == '__main__':
    import sys

    logger.info("Testing Claude handler with state tracking...")

    history = []
    collected = {key: None for key in get_field_keys()}

    test_messages = [
        "Hi, my name is Hadi",
        "V6B 1A1",
        "313",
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
