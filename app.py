import os
from dotenv import load_dotenv

load_dotenv()

# Print your credentials (just to verify they loaded)
print("✓ Twilio Account SID:", os.getenv('TWILIO_ACCOUNT_SID')[:10] + "...")
print("✓ Anthropic API Key:", os.getenv('ANTHROPIC_API_KEY')[:10] + "...")
print("✓ Twilio Phone Number:", os.getenv('TWILIO_PHONE_NUMBER'))
print("\nAll credentials loaded successfully!")


###sdsdsd