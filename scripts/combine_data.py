#!/usr/bin/env python3
"""
Script to combine CSV files from each table type across all epochs.
Places combined files in the data/combined folder with naming convention:
{table_name}_{start_epoch}_{end_epoch}.csv
"""

import os
import pandas as pd
import glob
import re
from pathlib import Path

def extract_epoch_from_filename(filename):
    """Extract epoch number from filename."""
    match = re.search(r'epoch[_=](\d+)', filename)
    if match:
        return int(match.group(1))
    return None

def get_table_name_from_path(file_path):
    """Extract table name from file path."""
    path_parts = Path(file_path).parts
    # Find the table type directory (e.g., 'epoch_performance', 'validators_main')
    for part in reversed(path_parts):
        if part in ['epoch_performance', 'validators_main', 'validators_backup']:
            return part
    return None

def combine_csv_files():
    """Combine CSV files by table type across all epochs."""
    
    # Base directories
    transformed_dir = "/Users/neeravmakwana/Desktop/github_repos/doublezero_data/data/transformed"
    combined_dir = "/Users/neeravmakwana/Desktop/github_repos/doublezero_data/data/combined"
    
    # Create combined directory if it doesn't exist
    os.makedirs(combined_dir, exist_ok=True)
    
    # Find all CSV files in transformed directory
    csv_pattern = os.path.join(transformed_dir, "**", "*.csv")
    all_csv_files = glob.glob(csv_pattern, recursive=True)
    
    print(f"Found {len(all_csv_files)} CSV files")
    
    # Group files by table type
    table_files = {}
    
    for csv_file in all_csv_files:
        table_name = get_table_name_from_path(csv_file)
        epoch = extract_epoch_from_filename(csv_file)
        
        if table_name and epoch is not None:
            if table_name not in table_files:
                table_files[table_name] = []
            table_files[table_name].append((epoch, csv_file))
            print(f"Found {table_name} file for epoch {epoch}: {os.path.basename(csv_file)}")
    
    # Process each table type
    for table_name, files in table_files.items():
        if not files:
            print(f"No files found for table: {table_name}")
            continue
            
        print(f"\nProcessing table: {table_name}")
        
        # Sort files by epoch
        files.sort(key=lambda x: x[0])
        
        # Get epoch range
        start_epoch = files[0][0]
        end_epoch = files[-1][0]
        
        print(f"Epoch range: {start_epoch} to {end_epoch}")
        print(f"Number of files: {len(files)}")
        
        # Read and combine all CSV files
        dataframes = []
        
        for epoch, file_path in files:
            try:
                df = pd.read_csv(file_path)
                dataframes.append(df)
                print(f"  Loaded epoch {epoch}: {len(df)} rows")
            except Exception as e:
                print(f"  Error loading {file_path}: {e}")
                continue
        
        if not dataframes:
            print(f"No valid dataframes found for {table_name}")
            continue
        
        # Combine all dataframes
        combined_df = pd.concat(dataframes, ignore_index=True)
        
        # Create output filename
        output_filename = f"{table_name}.csv"
        output_path = os.path.join(combined_dir, output_filename)
        
        # Save combined dataframe
        try:
            combined_df.to_csv(output_path, index=False)
            print(f"✓ Successfully created: {output_filename}")
            print(f"  Total rows: {len(combined_df)}")
            print(f"  Columns: {list(combined_df.columns)}")
        except Exception as e:
            print(f"✗ Error saving {output_filename}: {e}")
    
    # Create combined.csv by joining validators_main with epoch_performance
    create_combined_joined_file(combined_dir)
    
    print(f"\nCombined files saved to: {combined_dir}")

def add_city_country_columns(df):
    """
    Add city and country columns based on data_center_key parsing.
    
    Logic:
    city: IF len(SPLIT(SPLIT([Data Center Key], '-', 3),'/',2))>1
        THEN SPLIT(SPLIT([Data Center Key], '-', 3),'/',2)
    ELSE SPLIT([Data Center Key], '-', 3)
    END
    
    country: SPLIT([Data Center Key], '-', 2)
    """
    def parse_city(data_center_key):
        if pd.isna(data_center_key) or data_center_key == '':
            return None
        
        try:
            # Split by '-' and get the 3rd part (index 2)
            parts = str(data_center_key).split('-')
            if len(parts) < 3:
                return None
            
            third_part = parts[2]
            
            # Check if third part contains '/'
            if '/' in third_part:
                # Split by '/' and get the 2nd part (index 1)
                slash_parts = third_part.split('/')
                if len(slash_parts) > 1:
                    return slash_parts[1]
                else:
                    return third_part
            else:
                return third_part
        except Exception:
            return None
    
    def parse_country(data_center_key):
        if pd.isna(data_center_key) or data_center_key == '':
            return None
        
        try:
            # Split by '-' and get the 2nd part (index 1)
            parts = str(data_center_key).split('-')
            if len(parts) < 2:
                return None
            return parts[1]
        except Exception:
            return None
    
    # Create new columns
    df = df.copy()
    df['city'] = df['data_center_key'].apply(parse_city)
    df['country'] = df['data_center_key'].apply(parse_country)
    
    return df

def create_combined_joined_file(combined_dir):
    """Create combined.csv by left joining validators_main with epoch_performance."""
    
    print(f"\nCreating combined.csv with joined data...")
    
    # Load the combined datasets
    validators_main_path = os.path.join(combined_dir, "validators_main.csv")
    epoch_performance_path = os.path.join(combined_dir, "epoch_performance.csv")
    
    if not os.path.exists(validators_main_path):
        print(f"✗ Error: {validators_main_path} not found")
        return
    
    if not os.path.exists(epoch_performance_path):
        print(f"✗ Error: {epoch_performance_path} not found")
        return
    
    try:
        # Read the datasets
        validators_main_df = pd.read_csv(validators_main_path)
        epoch_performance_df = pd.read_csv(epoch_performance_path)
        
        print(f"  Loaded validators_main: {len(validators_main_df)} rows")
        print(f"  Loaded epoch_performance: {len(epoch_performance_df)} rows")
        
        # Check for and handle duplicates in epoch_performance
        duplicates = epoch_performance_df.groupby(['leader', 'epoch']).size()
        duplicate_count = (duplicates > 1).sum()
        if duplicate_count > 0:
            print(f"  Found {duplicate_count} duplicate (leader, epoch) combinations in epoch_performance")
            print("  Deduplicating by keeping the record with the latest updated_at timestamp...")
            
            # Sort by updated_at descending and drop duplicates, keeping the first (latest) record
            epoch_performance_df = epoch_performance_df.sort_values('updated_at', ascending=False)
            epoch_performance_df = epoch_performance_df.drop_duplicates(subset=['leader', 'epoch'], keep='first')
            
            print(f"  After deduplication: {len(epoch_performance_df)} rows")
        
        # Remove duplicate columns from epoch_performance before join
        # Keep only columns that are not in validators_main or are needed for join
        columns_to_remove = ['epoch', 'epoch_number', 'leader']
        epoch_performance_clean = epoch_performance_df.drop(columns=[col for col in columns_to_remove if col in epoch_performance_df.columns])
        
        print(f"  Removed columns from epoch_performance: {[col for col in columns_to_remove if col in epoch_performance_df.columns]}")
        print(f"  Remaining epoch_performance columns: {list(epoch_performance_clean.columns)}")
        
        # Perform left join: validators_main.account = epoch_performance.leader AND validators_main.epoch = epoch_performance.epoch
        # We need to add back the leader column temporarily for the join
        epoch_performance_for_join = epoch_performance_df.copy()
        
        combined_df = validators_main_df.merge(
            epoch_performance_for_join, 
            left_on=['account', 'epoch'], 
            right_on=['leader', 'epoch'], 
            how='left',
            suffixes=('', '_ep')
        )
        
        # Remove duplicate columns that came from the join
        # Remove columns with '_ep' suffix and the original duplicates
        columns_to_drop = []
        for col in combined_df.columns:
            if col.endswith('_ep'):
                columns_to_drop.append(col)
            elif col in ['epoch_number', 'leader'] and col in epoch_performance_df.columns:
                columns_to_drop.append(col)
        
        combined_df = combined_df.drop(columns=columns_to_drop)
        
        print(f"  After join: {len(combined_df)} rows")
        print(f"  Final columns: {len(combined_df.columns)}")
        
        # Add city and country columns based on data_center_key parsing
        if 'data_center_key' in combined_df.columns:
            print("  Adding city and country columns...")
            combined_df = add_city_country_columns(combined_df)
            print(f"  After adding city/country: {len(combined_df.columns)} columns")
        
        # Save the combined file
        combined_output_path = os.path.join(combined_dir, "combined.csv")
        combined_df.to_csv(combined_output_path, index=False)
        
        print(f"✓ Successfully created: combined.csv")
        print(f"  Total rows: {len(combined_df)}")
        print(f"  Total columns: {len(combined_df.columns)}")
        print(f"  Sample columns: {list(combined_df.columns)[:10]}...")
        
    except Exception as e:
        print(f"✗ Error creating combined.csv: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    combine_csv_files()
