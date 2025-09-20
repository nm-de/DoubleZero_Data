#!/usr/bin/env python3
"""
Extract validator data from validators.app API.

This script fetches comprehensive validator information including:
- Basic validator info (vote account, name, etc.)
- Doublezero usage flag (is_dz)
- Jito usage flag
- Software versions and client info
- Geographic location data
- Active stake information

Usage:
    python extract_validators_main.py
"""

import os
import sys
import logging
from datetime import datetime

# Add the scripts directory to the Python path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils import (
    Config, ValidatorsAppClient, setup_logging, save_json_data, 
    generate_filename, generate_epoch_filepath, get_current_epoch, get_epoch_list, log_data_summary
)

def extract_validators_main():
    """Extract validator data from validators.app API."""
    setup_logging(Config.LOG_LEVEL)
    logger = logging.getLogger(__name__)
    
    logger.info("Starting validators.app data extraction")
    
    # Validate API key
    config_issues = Config.validate_config()
    validators_app_key_issue = any('VALIDATORS_APP_API_KEY' in str(issue) for issue in config_issues)
    
    if validators_app_key_issue:
        logger.error("VALIDATORS_APP_API_KEY is missing or invalid!")
        logger.error("Please set VALIDATORS_APP_API_KEY in your .env file")
        raise ValueError("Missing or invalid VALIDATORS_APP_API_KEY")
    
    try:
        # Initialize API client
        client = ValidatorsAppClient()
        
        # Get list of epochs to process
        epochs_to_process = get_epoch_list()
        logger.info(f"Will process {len(epochs_to_process)} epochs: {epochs_to_process[0]} to {epochs_to_process[-1]}")
        
        # Fetch validator data once (validator data doesn't change by epoch)
        logger.info("Fetching validator data from validators.app API")
        validator_data = client.get_validators(Config.DEFAULT_NETWORK)
        
        # Log data summary
        if isinstance(validator_data, dict) and 'validators' in validator_data:
            validators_list = validator_data['validators']
            logger.info(f"Fetched {len(validators_list)} validators")
        elif isinstance(validator_data, list):
            validators_list = validator_data
            logger.info(f"Fetched {len(validators_list)} validators")
        else:
            logger.warning(f"Unexpected data structure: {type(validator_data)}")
            validators_list = []
        
        # Save data for each epoch
        saved_files = []
        for epoch in epochs_to_process:
            logger.info(f"Saving validator data for epoch {epoch}")
            
            # Add extraction metadata for this epoch
            extraction_metadata = {
                'extraction_timestamp': datetime.now().isoformat(),
                'epoch_number': epoch,
                'network': Config.DEFAULT_NETWORK,
                'source': 'validators.app',
                'total_validators': len(validators_list) if validators_list else 0
            }
            
            # Combine metadata with data
            complete_data = {
                'metadata': extraction_metadata,
                'validators': validators_list
            }
            
            # Generate filename and save data in epoch subfolder
            filename = generate_filename('validators_main', epoch, 'json')
            filepath = generate_epoch_filepath(Config.RAW_DATA_DIR, 'validators_main', epoch, filename)
            
            save_json_data(complete_data, filepath)
            saved_files.append(filepath)
        
        # Log extraction summary
        logger.info("Extraction completed successfully")
        logger.info(f"Data saved to {len(saved_files)} epoch folders")
        logger.info(f"Total validators extracted: {len(validators_list)}")
        logger.info(f"Epochs processed: {epochs_to_process[0]} to {epochs_to_process[-1]}")
        
        # Log sample of important fields if available
        if validators_list and len(validators_list) > 0:
            sample_validator = validators_list[0]
            important_fields = ['vote_account', 'name', 'is_dz', 'jito', 'software_version', 'active_stake']
            available_fields = [field for field in important_fields if field in sample_validator]
            logger.info(f"Available important fields: {available_fields}")
            
            # Check for is_dz field specifically
            dz_validators = [v for v in validators_list if v.get('is_dz') == True]
            logger.info(f"Validators with Doublezero enabled: {len(dz_validators)}")
        
        return saved_files
        
    except Exception as e:
        logger.error(f"Error during extraction: {e}")
        raise

def main():
    """Main function to run the extraction."""
    try:
        filepaths = extract_validators_main()
        print(f"Extraction completed successfully. Data saved to {len(filepaths)} epoch folders:")
        for filepath in filepaths:
            print(f"  - {filepath}")
    except Exception as e:
        print(f"Extraction failed: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
