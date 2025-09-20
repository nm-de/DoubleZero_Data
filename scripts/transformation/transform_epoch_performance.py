#!/usr/bin/env python3
"""
Transform Solana Compass epoch performance raw data into clean CSV format.

This script processes raw JSON data from Solana Compass API and converts it
into a clean, normalized CSV format suitable for analysis.

Usage:
    python transform_epoch_performance.py
    
The script will process data for epochs defined in the .env file (START_EPOCH to END_EPOCH).
"""

import os
import sys
import logging
import glob
import math
import pandas as pd
from datetime import datetime

# Add the scripts directory to the Python path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils import (
    Config, setup_logging, load_json_data, save_csv_data, 
    normalize_json_to_dataframe, clean_dataframe, add_metadata_columns,
    validate_required_columns, log_data_summary, get_epoch_list,
    generate_epoch_filepath
)

def get_epoch_performance_file(epoch: int):
    """Get the epoch performance file path for a specific epoch."""
    filename = f"epoch_performance_epoch_{epoch}.json"
    filepath = generate_epoch_filepath(Config.RAW_DATA_DIR, 'epoch_performance', epoch, filename)
    return filepath

def transform_epoch_performance():
    """Transform Solana Compass epoch performance raw data into clean CSV format."""
    setup_logging(Config.LOG_LEVEL)
    logger = logging.getLogger(__name__)
    
    logger.info("Starting Solana Compass epoch performance data transformation")
    
    try:
        # Get list of epochs to process
        epochs_to_process = get_epoch_list()
        logger.info(f"Will process {len(epochs_to_process)} epochs: {epochs_to_process[0]} to {epochs_to_process[-1]}")
        
        successful_epochs = []
        failed_epochs = []
        saved_files = []
        total_records_processed = 0
        
        # Process each epoch individually
        for epoch in epochs_to_process:
            logger.info(f"Processing epoch {epoch}")
            
            try:
                # Get file path for this epoch
                input_file = get_epoch_performance_file(epoch)
                
                if not os.path.exists(input_file):
                    logger.warning(f"Input file not found for epoch {epoch}: {input_file}")
                    failed_epochs.append(epoch)
                    continue
                
                # Load raw data
                raw_data = load_json_data(input_file)
                
                # Extract metadata and performance data
                metadata = raw_data.get('metadata', {})
                performance_data = raw_data.get('performance_data', [])
                
                if not performance_data:
                    logger.warning(f"No performance data found for epoch {epoch}")
                    failed_epochs.append(epoch)
                    continue
                
                logger.info(f"Processing {len(performance_data)} performance records for epoch {epoch}")
                
                # Add epoch-specific data to all records
                for record in performance_data:
                    # Ensure epoch number is set
                    record['epoch_number'] = epoch
                
                # Convert this epoch's data to DataFrame
                df = normalize_json_to_dataframe(performance_data, flatten=True)
                log_data_summary(df, f"Raw DataFrame for epoch {epoch}")
                
                # Process this epoch's data
                df_processed = process_epoch_data(df, epoch, logger)
                
                if df_processed is not None:
                    # Save this epoch's data in its own subfolder
                    output_path = save_epoch_data(df_processed, epoch, logger)
                    saved_files.append(output_path)
                    successful_epochs.append(epoch)
                    total_records_processed += len(df_processed)
                else:
                    failed_epochs.append(epoch)
                
            except Exception as e:
                logger.error(f"Error processing epoch {epoch}: {e}")
                failed_epochs.append(epoch)
                continue
        
        logger.info(f"Transformation completed")
        logger.info(f"Total performance records processed: {total_records_processed}")
        logger.info(f"Successful epochs: {len(successful_epochs)}/{len(epochs_to_process)}")
        logger.info(f"Files saved: {len(saved_files)}")
        
        if failed_epochs:
            logger.warning(f"Failed epochs: {failed_epochs}")
        
        return saved_files
        
    except Exception as e:
        logger.error(f"Error during transformation: {e}")
        raise

def process_epoch_data(df, epoch, logger):
    """Process data for a single epoch."""
    try:
        # Clean the DataFrame
        df_clean = clean_dataframe(df)
        
        # Create a DataFrame with the required fields
        df_final = pd.DataFrame()
        
        # Map the fields from the raw data to the required output
        if 'epoch' in df_clean.columns:
            df_final['epoch'] = df_clean['epoch']
        elif 'epoch_number' in df_clean.columns:
            df_final['epoch'] = df_clean['epoch_number']
        else:
            logger.warning(f"No epoch field found in data for epoch {epoch}")
        
        if 'epoch_number' in df_clean.columns:
            df_final['epoch_number'] = df_clean['epoch_number']
        elif 'epoch' in df_clean.columns:
            df_final['epoch_number'] = df_clean['epoch']
        else:
            logger.warning(f"No epoch_number field found in data for epoch {epoch}")
        
        # Direct field mappings
        field_mappings = {
            'created_at': 'created_at',
            'updated_at': 'updated_at', 
            'leader': 'leader',
            'skipped_percent': 'skipped_percent',
            'txns': 'txns',
            'median_block_time': 'median_block_time',
            'all_fees': 'all_fees',
            'jito_transactions': 'jito_transactions'
        }
        
        for output_field, input_field in field_mappings.items():
            if input_field in df_clean.columns:
                df_final[output_field] = df_clean[input_field]
            else:
                logger.warning(f"Field '{input_field}' not found in data for epoch {epoch}, setting to None")
                df_final[output_field] = None
        
        # Convert numeric columns
        numeric_columns = [
            'epoch', 'epoch_number', 'skipped_percent', 'txns', 
            'median_block_time', 'all_fees', 'jito_transactions'
        ]
        for col in numeric_columns:
            if col in df_final.columns:
                df_final[col] = pd.to_numeric(df_final[col], errors='coerce')

        # Process all_fees: divide by 10^9 and round to 1 decimal place
        df_final['all_fees'] = pd.to_numeric(df_final['all_fees'], errors='coerce')
        df_final['all_fees'] = df_final['all_fees'] / (10**9)  # Divide by 10^9
        df_final['all_fees'] = df_final['all_fees'].round(1)  # Round to 1 decimal place

        # Ensure epoch fields are integers
        for col in ['epoch', 'epoch_number']:
            if col in df_final.columns:
                df_final[col] = df_final[col].fillna(epoch).astype(int)
        
        # Add metadata columns to df_final
        df_final = add_metadata_columns(df_final, source='solana_compass')
        
        # Deduplicate based on leader and epoch, keeping the record with the latest updated_at
        initial_count = len(df_final)
        if 'leader' in df_final.columns and 'updated_at' in df_final.columns:
            # Check for duplicates
            duplicates = df_final.groupby(['leader', 'epoch']).size()
            duplicate_count = (duplicates > 1).sum()
            
            if duplicate_count > 0:
                logger.info(f"Epoch {epoch} - Found {duplicate_count} duplicate (leader, epoch) combinations")
                logger.info(f"Epoch {epoch} - Deduplicating by keeping record with latest updated_at...")
                
                # Sort by updated_at descending and drop duplicates, keeping the first (latest) record
                df_final = df_final.sort_values('updated_at', ascending=False)
                df_final = df_final.drop_duplicates(subset=['leader', 'epoch'], keep='first')
                
                final_count = len(df_final)
                logger.info(f"Epoch {epoch} - After deduplication: {final_count} records (removed {initial_count - final_count})")
        
        # Log performance statistics for this epoch
        logger.info(f"Epoch {epoch} - Records processed: {len(df_final)}")
        if 'median_block_time' in df_final.columns:
            median_block_time = df_final['median_block_time'].median()
            logger.info(f"Epoch {epoch} - Median block time: {median_block_time:.2f}ms")
        
        if 'skipped_percent' in df_final.columns:
            median_skip_rate = df_final['skipped_percent'].median()
            logger.info(f"Epoch {epoch} - Median skip rate: {median_skip_rate:.2f}%")
        
        return df_final
        
    except Exception as e:
        logger.error(f"Error processing epoch {epoch}: {e}")
        return None

def save_epoch_data(df, epoch, logger):
    """Save processed data for a single epoch in its own subfolder."""
    try:
        # Generate filename for this epoch
        filename = f"epoch_performance_epoch_{epoch}.csv"
        
        # Generate filepath using the same structure as raw data
        output_path = generate_epoch_filepath(Config.TRANSFORMED_DATA_DIR, 'epoch_performance', epoch, filename)
        
        # Save transformed data
        save_csv_data(df, output_path)
        
        logger.info(f"Epoch {epoch} - Transformed data saved to: {output_path}")
        
        return output_path
        
    except Exception as e:
        logger.error(f"Error saving epoch {epoch}: {e}")
        return None

def main():
    """Main function to run the transformation."""
    try:
        output_files = transform_epoch_performance()
        print(f"Transformation completed successfully. Data saved to {len(output_files)} epoch folders:")
        for output_file in output_files:
            print(f"  - {output_file}")
    except Exception as e:
        print(f"Transformation failed: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
