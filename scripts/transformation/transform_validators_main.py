#!/usr/bin/env python3
"""
Transform validators.app raw data into clean CSV format.

This script processes raw JSON data from validators.app API and converts it
into a clean, normalized CSV format suitable for analysis.

Usage:
    python transform_validators_main.py
    
The script will process data for epochs defined in the .env file (START_EPOCH to END_EPOCH).
"""

import os
import sys
import logging
import glob
import pandas as pd
import math
from datetime import datetime

# Add the scripts directory to the Python path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils import (
    Config, setup_logging, load_json_data, save_csv_data, 
    normalize_json_to_dataframe, clean_dataframe, add_metadata_columns,
    validate_required_columns, log_data_summary, get_epoch_list,
    generate_epoch_filepath
)

def get_validators_main_file(epoch: int):
    """Get the validators main file path for a specific epoch."""
    filename = f"validators_main_epoch_{epoch}.json"
    filepath = generate_epoch_filepath(Config.RAW_DATA_DIR, 'validators_main', epoch, filename)
    return filepath

def transform_validators_main():
    """Transform validators.app raw data into clean CSV format."""
    setup_logging(Config.LOG_LEVEL)
    logger = logging.getLogger(__name__)
    
    logger.info("Starting validators.app data transformation")
    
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
                input_file = get_validators_main_file(epoch)
                
                if not os.path.exists(input_file):
                    logger.warning(f"Input file not found for epoch {epoch}: {input_file}")
                    failed_epochs.append(epoch)
                    continue
                
                # Load raw data
                raw_data = load_json_data(input_file)
                
                # Extract metadata and validators data
                metadata = raw_data.get('metadata', {})
                validators_data = raw_data.get('validators', [])
                
                if not validators_data:
                    logger.warning(f"No validators data found for epoch {epoch}")
                    failed_epochs.append(epoch)
                    continue
                
                logger.info(f"Processing {len(validators_data)} validators for epoch {epoch}")
                
                # Add epoch-specific data to all records
                for record in validators_data:
                    # Ensure epoch number is set
                    record['epoch'] = epoch
                
                # Convert this epoch's data to DataFrame
                df = normalize_json_to_dataframe(validators_data, flatten=True)
                log_data_summary(df, f"Raw DataFrame for epoch {epoch}")
                
                # Process this epoch's data
                df_processed = process_validators_epoch_data(df, epoch, metadata, logger)
                
                if df_processed is not None:
                    # Save this epoch's data in its own subfolder
                    output_path = save_validators_epoch_data(df_processed, epoch, logger)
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
        logger.info(f"Total validators processed: {total_records_processed}")
        logger.info(f"Successful epochs: {len(successful_epochs)}/{len(epochs_to_process)}")
        logger.info(f"Files saved: {len(saved_files)}")
        
        if failed_epochs:
            logger.warning(f"Failed epochs: {failed_epochs}")
        
        return saved_files
        
    except Exception as e:
        logger.error(f"Error during transformation: {e}")
        raise

def process_validators_epoch_data(df, epoch, metadata, logger):
    """Process validators data for a single epoch."""
    try:
        # Clean the DataFrame
        df_clean = clean_dataframe(df)
        
        # Create a DataFrame with only the required fields
        df_final = pd.DataFrame()
        
        # Get network from metadata
        network = metadata.get('network', 'mainnet')
        
        # Map the fields from the raw data to the required output
        if 'epoch' in df_clean.columns:
            df_final['epoch'] = df_clean['epoch']
        else:
            df_final['epoch'] = epoch
        
        # Set network for all records
        df_final['network'] = network
        
        # Direct field mappings (input_field: output_field)
        field_mappings = {
            'account': 'account',
            'name': 'name',
            'www_url': 'www_url',
            'created_at': 'created_at',
            'jito': 'is_jito',  # Rename jito to is_jito
            'is_dz': 'is_doublezero',  # Rename is_dz to is_doublezero
            'is_active': 'is_active',
            'active_stake': 'active_stake',
            'software_version': 'software_version',
            'software_client': 'software_client',
            'data_center_key': 'data_center_key',
            'latitude': 'latitude',
            'longitude': 'longitude',
            'data_center_host': 'data_center_host'
        }
        
        for input_field, output_field in field_mappings.items():
            if input_field in df_clean.columns:
                df_final[output_field] = df_clean[input_field]
            else:
                logger.warning(f"Field '{input_field}' not found in data for epoch {epoch}, setting to None")
                df_final[output_field] = None
        
        # Process active_stake: divide by 10^9 and round up to integer
        if 'active_stake' in df_final.columns:
            df_final['active_stake'] = pd.to_numeric(df_final['active_stake'], errors='coerce')
            df_final['active_stake'] = df_final['active_stake'] / (10**9)  # Divide by 10^9
            df_final['active_stake'] = df_final['active_stake'].apply(lambda x: math.ceil(x) if pd.notna(x) else None)
            df_final['active_stake'] = df_final['active_stake'].astype('Int64')  # Use nullable integer type

        # Convert boolean columns
        boolean_columns = ['is_jito', 'is_doublezero', 'is_active']
        for col in boolean_columns:
            if col in df_final.columns:
                df_final[col] = df_final[col].astype(bool)
        
        # Convert numeric columns
        numeric_columns = ['epoch', 'latitude', 'longitude']
        for col in numeric_columns:
            if col in df_final.columns:
                df_final[col] = pd.to_numeric(df_final[col], errors='coerce')
        
        # Ensure epoch is integer
        if 'epoch' in df_final.columns:
            df_final['epoch'] = df_final['epoch'].fillna(epoch).astype(int)
        
        # Add metadata columns
        df_final = add_metadata_columns(df_final, source='validators.app')
        
        # Log performance statistics for this epoch
        logger.info(f"Epoch {epoch} - Validators processed: {len(df_final)}")
        
        if 'is_doublezero' in df_final.columns:
            dz_count = df_final['is_doublezero'].sum()
            total_count = len(df_final)
            logger.info(f"Epoch {epoch} - Doublezero validators: {dz_count}/{total_count} ({dz_count/total_count*100:.1f}%)")
        
        if 'is_jito' in df_final.columns:
            jito_count = df_final['is_jito'].sum()
            total_count = len(df_final)
            logger.info(f"Epoch {epoch} - Jito validators: {jito_count}/{total_count} ({jito_count/total_count*100:.1f}%)")
        
        return df_final
        
    except Exception as e:
        logger.error(f"Error processing epoch {epoch}: {e}")
        return None

def save_validators_epoch_data(df, epoch, logger):
    """Save processed validators data for a single epoch in its own subfolder."""
    try:
        # Generate filename for this epoch
        filename = f"validators_main_epoch_{epoch}.csv"
        
        # Generate filepath using the same structure as raw data
        output_path = generate_epoch_filepath(Config.TRANSFORMED_DATA_DIR, 'validators_main', epoch, filename)
        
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
        output_files = transform_validators_main()
        print(f"Transformation completed successfully. Data saved to {len(output_files)} epoch folders:")
        for output_file in output_files:
            print(f"  - {output_file}")
    except Exception as e:
        print(f"Transformation failed: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
