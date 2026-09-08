"""
Photo analysis handler.
Downloads photos from Twilio and analyzes them with Claude vision.
The analysis prompt and keyword extraction come from
config/photo_analysis.json - see CUSTOMIZE.md.
"""

import os
import base64
import requests
from dotenv import load_dotenv
from anthropic import Anthropic
from src.utils.logging import get_logger
from src.utils.config_loader import get_photo_analysis_config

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
    Analyze a photo using Claude vision, per config/photo_analysis.json.

    Args:
        image_data: Photo bytes
        media_type: Image media type (e.g., 'image/jpeg')

    Returns:
        dict with keys: analysis, visible_issues, urgency, recommendations
    """

    config = get_photo_analysis_config()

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
                            'text': config['analysis_prompt'].format(subject_noun=config['subject_noun'])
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
    """Extract visible issues from analysis using configured keywords."""
    config = get_photo_analysis_config()
    analysis_lower = analysis.lower()

    issues = [
        entry['label']
        for entry in config['issue_keywords']
        if any(keyword in analysis_lower for keyword in entry['keywords'])
    ]

    return issues if issues else [config['default_issue_label']]


def extract_urgency(analysis: str) -> str:
    """Extract urgency level from analysis using configured keywords."""
    config = get_photo_analysis_config()
    analysis_lower = analysis.lower()

    for entry in config['urgency_keywords']:
        if any(keyword in analysis_lower for keyword in entry['keywords']):
            return entry['label']

    return config['default_urgency_label']


def extract_recommendations(analysis: str) -> str:
    """Extract recommendations from analysis."""
    config = get_photo_analysis_config()

    if 'RECOMMENDATIONS:' in analysis:
        return analysis.split('RECOMMENDATIONS:')[1].strip()
    elif 'recommendation' in analysis.lower():
        # Find the line with recommendations
        for line in analysis.split('\n'):
            if 'recommendation' in line.lower():
                return line.replace('RECOMMENDATIONS:', '').replace('Recommendations:', '').strip()

    return config['default_recommendation']


def format_photo_analysis(analysis_dict: dict) -> str:
    """
    Format analysis for SMS (plain text, no markdown).
    """
    config = get_photo_analysis_config()

    if not analysis_dict['success']:
        return config['no_analysis_message']

    analysis = analysis_dict['analysis']

    # Remove markdown formatting (**)
    analysis = analysis.replace('**', '')

    # Keep SHORT for SMS (under 160 chars = 1 message)
    if len(analysis) > 150:
        analysis = analysis[:150]

    return f"{config['analysis_reply_prefix']}\n{analysis}"


if __name__ == '__main__':
    # Test with a sample image
    print("Photo handler loaded successfully")
