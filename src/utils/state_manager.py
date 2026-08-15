
"""
Client state management.
Saves and loads each client's conversation history to disk.
"""

import json
import os
from pathlib import Path
from datetime import datetime
from src.utils.logging import get_logger

logger = get_logger(__name__)

STATE_DIR = Path('client_states')
STATE_DIR.mkdir(exist_ok=True)


def get_state_file(phone_number: str) -> Path:
    """Return the file path for a client's state."""
    return STATE_DIR / f"{phone_number}.json"


def load_conversation(phone_number: str) -> dict:
    """
    Load a client's conversation history and metadata.
    If they're new, return an empty state.
    
    Args:
        phone_number: Client's phone number (e.g., +16045551234)
    
    Returns:
        dict with keys: phone, created_at, updated_at, history, collected_data
    """
    state_file = get_state_file(phone_number)
    
    if state_file.exists():
        try:
            with open(state_file, 'r') as f:
                state = json.load(f)
                logger.debug(f"Loaded state for {phone_number} ({len(state.get('history', []))} messages in history)")
                return state
        except json.JSONDecodeError as e:
            logger.error(f"Failed to load state file for {phone_number}: {e}")
            # Return empty state if file is corrupted
    
    # New client
    logger.info(f"New client: {phone_number}")
    return {
        'phone': phone_number,
        'created_at': datetime.now().isoformat(),
        'updated_at': None,
        'history': [],  # Claude conversation history
        'collected_data': {}  # Name, address, issue, urgency, preferred_time
    }


def save_conversation(phone_number: str, state: dict):
    """
    Save a client's conversation state to disk.
    
    Args:
        phone_number: Client's phone number
        state: State dict to save
    """
    state_file = get_state_file(phone_number)
    state['updated_at'] = datetime.now().isoformat()
    
    try:
        with open(state_file, 'w') as f:
            json.dump(state, f, indent=2)
        logger.debug(f"Saved state for {phone_number}")
    except Exception as e:
        logger.error(f"Failed to save state for {phone_number}: {e}")


def get_conversation_history(phone_number: str) -> list:
    """
    Get just the Claude conversation history for a client.
    
    Args:
        phone_number: Client's phone number
    
    Returns:
        List of {role, content} dicts for Claude API
    """
    state = load_conversation(phone_number)
    return state.get('history', [])


def update_conversation_history(phone_number: str, history: list):
    """
    Update Claude's conversation history for a client.
    
    Args:
        phone_number: Client's phone number
        history: Updated conversation history
    """
    state = load_conversation(phone_number)
    state['history'] = history
    save_conversation(phone_number, state)


def get_collected_data(caller: str) -> dict:
    """Get collected intake data for a caller."""
    try:
        state_file = f"client_states/{caller}.json"
        
        if not os.path.exists(state_file):
            return {}
        
        with open(state_file, 'r') as f:
            data = json.load(f)
        
        return data.get('collected_data', {})
    
    except Exception as e:
        logger.error(f"Error loading collected data: {e}")
        return {}


def update_collected_data(caller: str, key: str, value: str):
    """Update a specific field in collected data."""
    try:
        state_file = f"client_states/{caller}.json"
        data = {}
        
        # Load existing data
        if os.path.exists(state_file):
            with open(state_file, 'r') as f:
                data = json.load(f)
        
        # Update the field
        if 'collected_data' not in data:
            data['collected_data'] = {}
        
        data['collected_data'][key] = value
        
        # Save back
        with open(state_file, 'w') as f:
            json.dump(data, f, indent=2)
        
        logger.debug(f"Updated {caller} {key}={value}")
    
    except Exception as e:
        logger.error(f"Error updating collected data: {e}")


def clear_client_state(phone_number: str):
    """Delete a client's state file (for testing/cleanup)."""
    state_file = get_state_file(phone_number)
    if state_file.exists():
        state_file.unlink()
        logger.info(f"Cleared state for {phone_number}")


def get_all_clients() -> list:
    """Get list of all client phone numbers with active conversations."""
    clients = []
    for state_file in STATE_DIR.glob('*.json'):
        phone = state_file.stem
        clients.append(phone)
    return clients


def get_client_summary(phone_number: str) -> dict:
    """Get a summary of a client's intake progress."""
    state = load_conversation(phone_number)
    return {
        'phone': phone_number,
        'created_at': state.get('created_at'),
        'updated_at': state.get('updated_at'),
        'messages_count': len(state.get('history', [])),
        'data_collected': state.get('collected_data', {}),
    }