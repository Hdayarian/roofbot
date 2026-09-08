"""
Email handler for sending alerts via Gmail.
"""

import os
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from dotenv import load_dotenv
from src.utils.logging import get_logger
from src.utils.config_loader import format_prompt

load_dotenv()
logger = get_logger(__name__)

GMAIL_SENDER = os.getenv('GMAIL_SENDER')
GMAIL_PASSWORD = os.getenv('GMAIL_PASSWORD')
OWNER_EMAIL = os.getenv('OWNER_EMAIL')


def send_intake_alert(customer_info: dict, intake_info: dict) -> bool:
    """Send email alert when new intake arrives."""
    
    if not all([GMAIL_SENDER, GMAIL_PASSWORD, OWNER_EMAIL]):
        logger.warning("Gmail credentials not configured - skipping email")
        return False
    
    try:
        # Build email content
        urgency_emoji = "⚠️" if intake_info.get('urgency') == 'Immediate' else "📋"
        intake_type = intake_info.get('intake_type', 'unknown')

        subject = format_prompt(
            'email_subject_template',
            urgency_emoji=urgency_emoji,
            name=customer_info.get('name', 'Unknown'),
            urgency=intake_info.get('urgency', 'Normal'),
        )
        email_heading = format_prompt('email_heading')
        issue_section_heading = format_prompt('email_issue_section_heading')

        html_body = f"""
        <html>
            <body style="font-family: Arial, sans-serif; color: #333;">
                <h2 style="color: #667eea;">{email_heading}</h2>

                <h3>Customer Information</h3>
                <table style="border-collapse: collapse; width: 100%;">
                    <tr style="background: #f5f5f5;">
                        <td style="padding: 10px; border: 1px solid #ddd;"><b>Name</b></td>
                        <td style="padding: 10px; border: 1px solid #ddd;">{customer_info.get('name', 'N/A')}</td>
                    </tr>
                    <tr>
                        <td style="padding: 10px; border: 1px solid #ddd;"><b>Phone</b></td>
                        <td style="padding: 10px; border: 1px solid #ddd;"><a href="tel:{customer_info.get('phone')}">{customer_info.get('phone')}</a></td>
                    </tr>
                    <tr style="background: #f5f5f5;">
                        <td style="padding: 10px; border: 1px solid #ddd;"><b>Postal Code</b></td>
                        <td style="padding: 10px; border: 1px solid #ddd;">{intake_info.get('postal_code', 'N/A')}</td>
                    </tr>
                    <tr>
                        <td style="padding: 10px; border: 1px solid #ddd;"><b>Unit/House #</b></td>
                        <td style="padding: 10px; border: 1px solid #ddd;">{intake_info.get('unit_number', 'N/A')}</td>
                    </tr>
                </table>
                
                <h3>{issue_section_heading}</h3>
                <table style="border-collapse: collapse; width: 100%;">
                    <tr style="background: #f5f5f5;">
                        <td style="padding: 10px; border: 1px solid #ddd;"><b>Issue</b></td>
                        <td style="padding: 10px; border: 1px solid #ddd;">{intake_info.get('issue', 'N/A')}</td>
                    </tr>
                    <tr>
                        <td style="padding: 10px; border: 1px solid #ddd;"><b>Urgency</b></td>
                        <td style="padding: 10px; border: 1px solid #ddd;">
                            <b style="color: {'red' if intake_info.get('urgency') == 'Immediate' else 'green'};">
                                {intake_info.get('urgency', 'N/A')}
                            </b>
                        </td>
                    </tr>
                    <tr style="background: #f5f5f5;">
                        <td style="padding: 10px; border: 1px solid #ddd;"><b>Preferred Visit</b></td>
                        <td style="padding: 10px; border: 1px solid #ddd;">{intake_info.get('visit_time', 'N/A')}</td>
                    </tr>
                    <tr>
                        <td style="padding: 10px; border: 1px solid #ddd;"><b>Intake Type</b></td>
                        <td style="padding: 10px; border: 1px solid #ddd;">
                            {'📞 Voice Call' if intake_type == 'voice' else '💬 SMS' if intake_type == 'sms' else '🎙️ Voicemail'}
                        </td>
                    </tr>
                </table>
                
                <hr style="margin-top: 20px; border: none; border-top: 1px solid #ddd;">
                
                <p style="color: #666; font-size: 12px;">
                    <a href="http://localhost:5000/dashboard" style="color: #667eea; text-decoration: none; font-weight: bold;">
                        View in Dashboard →
                    </a>
                </p>
            </body>
        </html>
        """
        
        # Send email
        msg = MIMEMultipart('alternative')
        msg['Subject'] = subject
        msg['From'] = GMAIL_SENDER
        msg['To'] = OWNER_EMAIL
        
        msg.attach(MIMEText(html_body, 'html'))
        
        # Connect to Gmail SMTP
        with smtplib.SMTP_SSL('smtp.gmail.com', 465) as server:
            server.login(GMAIL_SENDER, GMAIL_PASSWORD)
            server.send_message(msg)
        
        logger.info(f"✓ Email alert sent to {OWNER_EMAIL}")
        return True
    
    except Exception as e:
        logger.error(f"Error sending email: {e}", exc_info=True)
        return False