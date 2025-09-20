#!/usr/bin/env python3
"""
Extract epoch performance data from Solana Compass API.

This script fetches performance metrics for validators across multiple epochs including:
- Median block time
- Transaction counts
- Skip rates

Usage:
    python extract_epoch_performance.py
    
The script will fetch data for the last 30 epochs (configurable in .env file).
"""

import os
import sys
import logging
import time
from datetime import datetime

# Add the scripts directory to the Python path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils import (
    Config, SolanaCompassClient, setup_logging, save_json_data, load_json_data,
    generate_filename, generate_epoch_filepath, get_current_epoch, get_epoch_list
)

def extract_epoch_performance():
    """Extract epoch performance data from Solana Compass API."""
    setup_logging(Config.LOG_LEVEL)
    logger = logging.getLogger(__name__)
    
    logger.info("Starting Solana Compass API data extraction")
    
    try:
        # Initialize API client
        client = SolanaCompassClient()
        
        # Get list of epochs to process
        epochs_to_process = get_epoch_list()
        logger.info(f"Will process {len(epochs_to_process)} epochs: {epochs_to_process[0]} to {epochs_to_process[-1]}")
        
        successful_epochs = []
        failed_epochs = []
        saved_files = []
        total_performance_records = 0
        
        # Fetch and save data for each epoch individually
        for epoch in epochs_to_process:
            logger.info(f"Fetching performance data for epoch {epoch}")
            
            try:
                epoch_data = client.get_epoch_performance(epoch)
                
                if epoch_data:
                    # Add epoch number to each record
                    for record in epoch_data:
                        record['epoch_number'] = epoch
                    
                    # Add extraction metadata for this specific epoch
                    extraction_metadata = {
                        'extraction_timestamp': datetime.now().isoformat(),
                        'source': 'solana_compass',
                        'epoch_number': epoch,
                        'total_performance_records': len(epoch_data)
                    }
                    
                    # Combine metadata with data for this epoch
                    complete_data = {
                        'metadata': extraction_metadata,
                        'performance_data': epoch_data
                    }
                    
                    # Generate filename and save data in epoch subfolder
                    filename = generate_filename('epoch_performance', epoch, 'json')
                    filepath = generate_epoch_filepath(Config.RAW_DATA_DIR, 'epoch_performance', epoch, filename)
                    
                    save_json_data(complete_data, filepath)
                    saved_files.append(filepath)
                    
                    successful_epochs.append(epoch)
                    total_performance_records += len(epoch_data)
                    logger.info(f"Fetched and saved {len(epoch_data)} performance records for epoch {epoch}")
                else:
                    logger.warning(f"No data returned for epoch {epoch}")
                    failed_epochs.append(epoch)
                    
            except Exception as e:
                logger.error(f"Error fetching data for epoch {epoch}: {e}")
                failed_epochs.append(epoch)
                continue
            
            # Delay between epochs to avoid rate limiting
            if epoch != epochs_to_process[-1]:  # Don't delay after the last epoch
                logger.info(f"Waiting {Config.API_DELAY_BETWEEN_EPOCHS}s before next epoch...")
                time.sleep(Config.API_DELAY_BETWEEN_EPOCHS)
        
        # Log extraction summary
        logger.info("Extraction completed")
        logger.info(f"Data saved to {len(saved_files)} epoch folders")
        logger.info(f"Total performance records extracted: {total_performance_records}")
        logger.info(f"Successful epochs: {len(successful_epochs)}/{len(epochs_to_process)}")
        logger.info(f"Epochs processed: {epochs_to_process[0]} to {epochs_to_process[-1]}")
        
        if failed_epochs:
            logger.warning(f"Failed epochs: {failed_epochs}")
        
        # Log sample of important fields if available (from first successful epoch)
        if successful_epochs:
            # Read back one file to check the data structure
            try:
                sample_data = load_json_data(saved_files[0])
                if 'performance_data' in sample_data and len(sample_data['performance_data']) > 0:
                    sample_record = sample_data['performance_data'][0]
                    important_fields = ['validator_id', 'epoch_number', 'median_block_time', 'txns', 'skipped_percent']
                    available_fields = [field for field in important_fields if field in sample_record]
                    logger.info(f"Available important fields: {available_fields}")
                    logger.info(f"Sample record fields: {list(sample_record.keys())}")
            except Exception as e:
                logger.warning(f"Could not analyze sample data: {e}")
        
        return saved_files
        
    except Exception as e:
        logger.error(f"Error during extraction: {e}")
        raise

def main():
    """Main function to run the extraction."""
    try:
        filepaths = extract_epoch_performance()
        print(f"Extraction completed successfully. Data saved to {len(filepaths)} epoch folders:")
        for filepath in filepaths:
            print(f"  - {filepath}")
    except Exception as e:
        print(f"Extraction failed: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
