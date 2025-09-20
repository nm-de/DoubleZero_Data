"""
Data processing utilities for the Solana validator data pipeline.
"""
import json
import pandas as pd
import os
import logging
from datetime import datetime
from typing import Dict, List, Any, Optional

# Import Config at the end to avoid circular imports
try:
    from .config import Config
except ImportError:
    Config = None

logger = logging.getLogger(__name__)

def setup_logging(level: str = 'INFO'):
    """Set up logging configuration."""
    logging.basicConfig(
        level=getattr(logging, level.upper()),
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )

def ensure_directory_exists(directory: str):
    """Ensure a directory exists, create if it doesn't."""
    if not os.path.exists(directory):
        os.makedirs(directory, exist_ok=True)
        logger.info(f"Created directory: {directory}")

def save_json_data(data: Any, filepath: str):
    """Save data as JSON file."""
    ensure_directory_exists(os.path.dirname(filepath))
    
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    
    logger.info(f"Saved JSON data to: {filepath}")

def load_json_data(filepath: str) -> Any:
    """Load data from JSON file."""
    with open(filepath, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    logger.info(f"Loaded JSON data from: {filepath}")
    return data

def save_csv_data(df: pd.DataFrame, filepath: str):
    """Save DataFrame as CSV file."""
    ensure_directory_exists(os.path.dirname(filepath))
    
    df.to_csv(filepath, index=False, encoding='utf-8')
    logger.info(f"Saved CSV data to: {filepath} ({len(df)} rows, {len(df.columns)} columns)")

def load_csv_data(filepath: str) -> pd.DataFrame:
    """Load DataFrame from CSV file."""
    df = pd.read_csv(filepath, encoding='utf-8')
    logger.info(f"Loaded CSV data from: {filepath} ({len(df)} rows, {len(df.columns)} columns)")
    return df

def generate_timestamp() -> str:
    """Generate timestamp string for file naming."""
    return datetime.now().strftime("%Y%m%d_%H%M%S")

def generate_filename(prefix: str, epoch: Optional[int] = None, extension: str = 'json') -> str:
    """Generate filename without timestamp to allow overwriting."""
    if epoch is not None:
        return f"{prefix}_epoch_{epoch}.{extension}"
    else:
        return f"{prefix}.{extension}"

def generate_epoch_filepath(base_dir: str, data_type: str, epoch: int, filename: str) -> str:
    """Generate filepath with epoch subfolder structure: base_dir/data_type/epoch=N/filename"""
    epoch_folder = f"epoch={epoch}"
    return os.path.join(base_dir, data_type, epoch_folder, filename)

def flatten_dict(d: Dict[str, Any], parent_key: str = '', sep: str = '_') -> Dict[str, Any]:
    """Flatten nested dictionary."""
    items = []
    for k, v in d.items():
        new_key = f"{parent_key}{sep}{k}" if parent_key else k
        if isinstance(v, dict):
            items.extend(flatten_dict(v, new_key, sep=sep).items())
        else:
            items.append((new_key, v))
    return dict(items)

def normalize_json_to_dataframe(data: List[Dict[str, Any]], flatten: bool = True) -> pd.DataFrame:
    """Convert list of dictionaries to normalized DataFrame."""
    if not data:
        logger.warning("No data to normalize")
        return pd.DataFrame()
    
    if flatten:
        # Flatten nested dictionaries
        flattened_data = [flatten_dict(item) for item in data]
        df = pd.DataFrame(flattened_data)
    else:
        df = pd.DataFrame(data)
    
    logger.info(f"Normalized data to DataFrame: {len(df)} rows, {len(df.columns)} columns")
    return df

def clean_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """Clean DataFrame by handling missing values and data types."""
    if df.empty:
        return df
    
    # Create a copy to avoid modifying the original
    df_clean = df.copy()
    
    # Convert object columns to string where appropriate
    for col in df_clean.columns:
        if df_clean[col].dtype == 'object':
            # Try to convert to numeric if possible
            numeric_series = pd.to_numeric(df_clean[col], errors='ignore')
            if not numeric_series.equals(df_clean[col]):
                df_clean[col] = numeric_series
            else:
                # Convert to string and handle None/NaN
                df_clean[col] = df_clean[col].astype(str).replace('nan', '')
    
    logger.info(f"Cleaned DataFrame: {len(df_clean)} rows, {len(df_clean.columns)} columns")
    return df_clean

def add_metadata_columns(df: pd.DataFrame, epoch: Optional[int] = None, source: str = '') -> pd.DataFrame:
    """Add metadata columns to DataFrame."""
    if df.empty:
        return df
    
    df_meta = df.copy()
    df_meta['extraction_timestamp'] = datetime.now().isoformat()
    df_meta['data_source'] = source
    
    if epoch is not None:
        df_meta['epoch_number'] = epoch
    
    return df_meta

def validate_required_columns(df: pd.DataFrame, required_columns: List[str]) -> List[str]:
    """Validate that required columns exist in DataFrame."""
    missing_columns = [col for col in required_columns if col not in df.columns]
    
    if missing_columns:
        logger.warning(f"Missing required columns: {missing_columns}")
    
    return missing_columns

def get_current_epoch() -> int:
    """Get the current Solana epoch number (placeholder implementation)."""
    # This is a placeholder - in a real implementation, you would
    # fetch this from a Solana RPC endpoint or API
    # Updated to current epoch as of September 2025
    return 851

def get_epoch_list(num_epochs: int = 30, start_epoch: Optional[int] = None, end_epoch: Optional[int] = None) -> List[int]:
    """Get list of epoch numbers.
    
    Args:
        num_epochs: Number of epochs to process (used if start_epoch/end_epoch not provided)
        start_epoch: Starting epoch number (inclusive)
        end_epoch: Ending epoch number (inclusive)
    
    Returns:
        List of epoch numbers to process
    """
    # Use provided parameters first, then try Config values, then fallback to old behavior
    if start_epoch is not None and end_epoch is not None:
        if start_epoch > end_epoch:
            raise ValueError(f"start_epoch ({start_epoch}) must be <= end_epoch ({end_epoch})")
        return list(range(start_epoch, end_epoch + 1))
    elif Config is not None:
        # Use Config values if available
        config_start = getattr(Config, 'START_EPOCH', None)
        config_end = getattr(Config, 'END_EPOCH', None)
        if config_start is not None and config_end is not None:
            if config_start > config_end:
                raise ValueError(f"START_EPOCH ({config_start}) must be <= END_EPOCH ({config_end})")
            return list(range(config_start, config_end + 1))
    
    # Fallback to old behavior
    current_epoch = get_current_epoch()
    return list(range(current_epoch - num_epochs + 1, current_epoch + 1))

def log_data_summary(df: pd.DataFrame, title: str = "Data Summary"):
    """Log summary statistics about the DataFrame."""
    if df.empty:
        logger.info(f"{title}: DataFrame is empty")
        return
    
    logger.info(f"{title}:")
    logger.info(f"  Rows: {len(df)}")
    logger.info(f"  Columns: {len(df.columns)}")
    logger.info(f"  Memory usage: {df.memory_usage(deep=True).sum() / 1024 / 1024:.2f} MB")
    
    # Log column info
    logger.info("  Column types:")
    for dtype, count in df.dtypes.value_counts().items():
        logger.info(f"    {dtype}: {count} columns")
    
    # Log missing values
    missing_values = df.isnull().sum()
    if missing_values.sum() > 0:
        logger.info("  Missing values:")
        for col, missing_count in missing_values[missing_values > 0].items():
            logger.info(f"    {col}: {missing_count} ({missing_count/len(df)*100:.1f}%)")
