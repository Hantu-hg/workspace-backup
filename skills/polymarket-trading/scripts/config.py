import os
from dotenv import load_dotenv

load_dotenv()

# API Credentials
API_KEY = os.getenv("POLY_API_KEY")
API_SECRET = os.getenv("POLY_API_SECRET")
API_PASSPHRASE = os.getenv("POLY_API_PASSPHRASE")
ADDRESS = os.getenv("POLY_ADDRESS")  # proxy wallet
SIGNER = os.getenv("POLY_SIGNER")    # MetaMask signer
PRIVATE_KEY = os.getenv("POLY_PRIVATE_KEY")

# Polymarket endpoints
CLOB_HOST = "https://clob.polymarket.com"
GAMMA_HOST = "https://gamma-api.polymarket.com"

# Chain config (Polygon)
CHAIN_ID = 137

# Risk Management
MAX_POSITION_SIZE = float(os.getenv("MAX_POSITION_SIZE", 50))
MAX_TOTAL_EXPOSURE = float(os.getenv("MAX_TOTAL_EXPOSURE", 500))
MIN_EDGE = float(os.getenv("MIN_EDGE", 0.03))
STOP_LOSS_PCT = float(os.getenv("STOP_LOSS_PCT", 0.5))
