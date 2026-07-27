"""
Photo analysis handler.
Downloads photos from Twilio and analyzes them with Claude vision.
"""

import os
import base64
import requests
from dotenv import load_dotenv
from anthropic import Anthropic
from src.utils.logging import get_logger

load_dotenv()
logger = get_logger(__name__)

client = Anthropic()

TWILIO_ACCOUNT_SID = os.getenv('TWILIO_ACCOUNT_SID')
TWILIO_AUTH_TOKEN = os.getenv('TWILIO_AUTH_TOKEN')


def download_photo(media_url: str) -> bytes:
    """
    Download photo from Twilio media URL.
    
    Args:
        media_url: URL provided by Twilio webhook
    
    Returns:
        Photo bytes
    """
    logger.debug(f"Downloading photo from {media_url}")
    
    try:
        # Twilio URLs require authentication
        response = requests.get(
            media_url,
            auth=(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN)
        )
        response.raise_for_status()
        
        logger.debug(f"Downloaded {len(response.content)} bytes")
        return response.content
        
    except Exception as e:
        logger.error(f"Failed to download photo: {e}")
        raise


def get_media_type(content_type: str) -> str:
    """
    Convert content-type to Claude vision media type.
    
    Args:
        content_type: Content-Type from Twilio (e.g., 'image/jpeg')
    
    Returns:
        Media type for Claude ('image/jpeg', 'image/png', etc.)
    """
    # Map common types
    type_map = {
        'image/jpeg': 'image/jpeg',
        'image/jpg': 'image/jpeg',
        'image/png': 'image/png',
        'image/webp': 'image/webp',
        'image/gif': 'image/gif',
    }
    
    # Default to jpeg if unknown
    return type_map.get(content_type, 'image/jpeg')


def analyze_roof_photo(image_data: bytes, media_type: str) -> dict:
    """
    Analyze a roof photo using Claude vision.
    
    Args:
        image_data: Photo bytes
        media_type: Image media type (e.g., 'image/jpeg')
    
    Returns:
        dict with keys: analysis, visible_issues, urgency, recommendations
    """
    
    # Convert to base64
    image_base64 = base64.standard_b64encode(image_data).decode('utf-8')
    
    logger.debug(f"Analyzing photo ({len(image_data)} bytes, type: {media_type})")
    
    try:
        # Call Claude with vision
        response = client.messages.create(
            model='claude-opus-4-6',
            max_tokens=500,
            messages=[
                {
                    'role': 'user',
                    'content': [
                        {
                            'type': 'image',
                            'source': {
                                'type': 'base64',
                                'media_type': media_type,
                                'data': image_base64
                            }
                        },
                        {
                            'type': 'text',
                            'text': """Analyze this roof photo BRIEFLY. 

Be concise - max 200 words.

Format:
ISSUES: [damage seen]
URGENCY: [immediate/soon/can wait]
ACTION: [what to do]

Keep it SHORT for text message."""
                        }
                    ]
                }
            ]
        )
        
        analysis_text = response.content[0].text
        logger.info(f"Photo analysis complete")
        logger.debug(f"Analysis: {analysis_text[:200]}")
        
        return {
            'success': True,
            'analysis': analysis_text,
            'visible_issues': extract_issues(analysis_text),
            'urgency': extract_urgency(analysis_text),
            'recommendations': extract_recommendations(analysis_text)
        }
        
    except Exception as e:
        logger.error(f"Photo analysis failed: {e}", exc_info=True)
        return {
            'success': False,
            'error': str(e),
            'analysis': None,
            'visible_issues': [],
            'urgency': None,
            'recommendations': None
        }


def extract_issues(analysis: str) -> list:
    """Extract visible issues from analysis."""
    issues = []
    if 'leak' in analysis.lower():
        issues.append('Leak')
    if 'missing' in analysis.lower() or 'shingle' in analysis.lower():
        issues.append('Missing shingles')
    if 'damage' in analysis.lower() or 'crack' in analysis.lower():
        issues.append('Damage/cracks')
    if 'wear' in analysis.lower() or 'aged' in analysis.lower():
        issues.append('Wear/age')
    if 'moss' in analysis.lower() or 'algae' in analysis.lower():
        issues.append('Moss/algae growth')
    if 'flashing' in analysis.lower():
        issues.append('Flashing issues')
    
    return issues if issues else ['General wear visible']


def extract_urgency(analysis: str) -> str:
    """Extract urgency level from analysis."""
    analysis_lower = analysis.lower()
    
    if any(word in analysis_lower for word in ['immediate', 'urgent', 'emergency', 'asap', 'right now', 'critical']):
        return 'Immediate'
    elif any(word in analysis_lower for word in ['soon', 'this week', 'important', 'should', 'recommend']):
        return 'Soon'
    else:
        return 'Can wait'


def extract_recommendations(analysis: str) -> str:
    """Extract recommendations from analysis."""
    if 'RECOMMENDATIONS:' in analysis:
        return analysis.split('RECOMMENDATIONS:')[1].strip()
    elif 'recommendation' in analysis.lower():
        # Find the line with recommendations
        for line in analysis.split('\n'):
            if 'recommendation' in line.lower():
                return line.replace('RECOMMENDATIONS:', '').replace('Recommendations:', '').strip()
    
    return "Professional inspection recommended"


def format_photo_analysis(analysis_dict: dict) -> str:
    """
    Format analysis for SMS (plain text, no markdown).
    """
    
    if not analysis_dict['success']:
        return "Couldn't analyze photo. Try again."
    
    analysis = analysis_dict['analysis']
    
    # Remove markdown formatting (**)
    analysis = analysis.replace('**', '')
    
    # Keep SHORT for SMS (under 160 chars = 1 message)
    if len(analysis) > 150:
        analysis = analysis[:150]
    
    return f"Roof analysis:\n{analysis}"


if __name__ == '__main__':
    # Test with a sample image
    print("Photo handler loaded successfully")