"""
Configuration management for the Solana validator data pipeline.
"""
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

class Config:
    """Configuration class for API endpoints and settings."""
    
    # API Keys (secrets - keep in .env file)
    VALIDATORS_APP_API_KEY = os.getenv('VALIDATORS_APP_API_KEY')
    SOLANA_BEACH_API_KEY = os.getenv('SOLANA_BEACH_API_KEY')
    
    # Non-secret Configuration (moved from .env to config.py)
    EPOCHS_TO_PROCESS = 1  # Deprecated - use START_EPOCH and END_EPOCH instead
    DEFAULT_NETWORK = 'mainnet'
    LOG_LEVEL = 'INFO'
    
    # API Base URLs
    VALIDATORS_APP_BASE_URL = 'https://www.validators.app/api/v1/'
    SOLANA_BEACH_BASE_URL = 'https://api.solanabeach.io/v1/'
    SOLANA_COMPASS_BASE_URL = 'https://solanacompass.com/api/'
    
    # Epoch Configuration - Set the range of epochs to process
    START_EPOCH = 835
    END_EPOCH = 851
    
    # Data paths
    BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    RAW_DATA_DIR = os.path.join(BASE_DIR, 'data', 'raw')
    TRANSFORMED_DATA_DIR = os.path.join(BASE_DIR, 'data', 'transformed')
    
    # API endpoints
    VALIDATORS_APP_ENDPOINT = f"{VALIDATORS_APP_BASE_URL}/validators/{DEFAULT_NETWORK}.json"
    SOLANA_BEACH_VALIDATORS_ENDPOINT = f"{SOLANA_BEACH_BASE_URL}/validators"
    SOLANA_COMPASS_EPOCH_PERFORMANCE_ENDPOINT = f"{SOLANA_COMPASS_BASE_URL}/epoch-performance"
    
    # Request settings
    REQUEST_TIMEOUT = 30
    MAX_RETRIES = 3
    RETRY_BACKOFF_FACTOR = 1
    
    # API Rate Limiting (delays in seconds)
    API_DELAY_BETWEEN_REQUESTS = 0.5
    API_DELAY_BETWEEN_PAGES = 1.0
    API_DELAY_BETWEEN_EPOCHS = 2.0
    
    @classmethod
    def validate_config(cls):
        """Validate required configuration."""
        issues = []
        
        if not cls.VALIDATORS_APP_API_KEY or cls.VALIDATORS_APP_API_KEY == 'your_api_key_here':
            issues.append("VALIDATORS_APP_API_KEY is not set or still has placeholder value")
        
        if not cls.SOLANA_BEACH_API_KEY or cls.SOLANA_BEACH_API_KEY == 'your_api_key_here':
            issues.append("SOLANA_BEACH_API_KEY is not set or still has placeholder value")
        
        return issues
