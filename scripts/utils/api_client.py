"""
HTTP client utilities for API requests with retry logic and error handling.
"""
import requests
import time
import logging
from typing import Dict, Optional, Any
from urllib.parse import urljoin, urlencode

from .config import Config

logger = logging.getLogger(__name__)

class APIClient:
    """HTTP client with retry logic and error handling."""
    
    def __init__(self, base_url: str, headers: Optional[Dict[str, str]] = None):
        self.base_url = base_url
        self.session = requests.Session()
        
        # Set default headers
        default_headers = {
            'User-Agent': 'DoublezeroDataPipeline/1.0',
            'Accept': 'application/json',
            'Content-Type': 'application/json'
        }
        
        if headers:
            default_headers.update(headers)
            
        self.session.headers.update(default_headers)
    
    def _make_request(self, method: str, endpoint: str, params: Optional[Dict] = None, 
                     data: Optional[Dict] = None, **kwargs) -> requests.Response:
        """Make HTTP request with retry logic."""
        url = urljoin(self.base_url, endpoint)
        
        for attempt in range(Config.MAX_RETRIES + 1):
            try:
                response = self.session.request(
                    method=method,
                    url=url,
                    params=params,
                    json=data,
                    timeout=Config.REQUEST_TIMEOUT,
                    **kwargs
                )
                
                # Check for rate limiting
                if response.status_code == 429:
                    retry_after = int(response.headers.get('Retry-After', 60))
                    # Add extra buffer time to avoid immediate re-rate limiting
                    wait_time = retry_after + 5
                    logger.warning(f"Rate limited. Waiting {wait_time} seconds (retry-after: {retry_after} + 5s buffer)...")
                    time.sleep(wait_time)
                    continue
                
                # Handle authentication errors with better messages
                if response.status_code == 401:
                    logger.error(f"Authentication failed (401 Unauthorized) for {url}")
                    logger.error("This usually means:")
                    logger.error("  - API key is missing or invalid")
                    logger.error("  - API key format is incorrect")
                    logger.error("  - API key has expired")
                    raise requests.exceptions.HTTPError(f"401 Unauthorized: Invalid or missing API key for {url}")
                
                elif response.status_code == 403:
                    logger.error(f"Access forbidden (403 Forbidden) for {url}")
                    logger.error("This usually means:")
                    logger.error("  - API key is missing from Authorization header")
                    logger.error("  - API key doesn't have required permissions")
                    logger.error("  - Rate limit exceeded")
                    raise requests.exceptions.HTTPError(f"403 Forbidden: Access denied for {url}")
                
                # Raise for HTTP errors
                response.raise_for_status()
                return response
                
            except requests.exceptions.RequestException as e:
                if attempt == Config.MAX_RETRIES:
                    logger.error(f"Request failed after {Config.MAX_RETRIES + 1} attempts: {e}")
                    raise
                
                # Don't retry authentication errors
                if hasattr(e, 'response') and e.response and e.response.status_code in [401, 403]:
                    logger.error(f"Authentication error, not retrying: {e}")
                    raise
                
                wait_time = Config.RETRY_BACKOFF_FACTOR * (2 ** attempt)
                logger.warning(f"Request failed (attempt {attempt + 1}), retrying in {wait_time}s: {e}")
                time.sleep(wait_time)
    
    def get(self, endpoint: str, params: Optional[Dict] = None, **kwargs) -> requests.Response:
        """Make GET request."""
        return self._make_request('GET', endpoint, params=params, **kwargs)
    
    def post(self, endpoint: str, data: Optional[Dict] = None, **kwargs) -> requests.Response:
        """Make POST request."""
        return self._make_request('POST', endpoint, data=data, **kwargs)
    
    def get_json(self, endpoint: str, params: Optional[Dict] = None, **kwargs) -> Dict[str, Any]:
        """Make GET request and return JSON response."""
        response = self.get(endpoint, params=params, **kwargs)
        return response.json()
    
    def get_paginated_data(self, endpoint: str, params: Optional[Dict] = None, 
                          limit_param: str = 'limit', offset_param: str = 'offset',
                          page_size: int = 100, max_pages: Optional[int] = None) -> list:
        """Get paginated data from API endpoint."""
        all_data = []
        offset = 0
        page = 0
        
        if params is None:
            params = {}
        
        while True:
            # Set pagination parameters
            page_params = params.copy()
            page_params[limit_param] = page_size
            page_params[offset_param] = offset
            
            logger.info(f"Fetching page {page + 1} (offset: {offset})")
            
            try:
                response_data = self.get_json(endpoint, params=page_params)
                
                # Handle different response structures
                if isinstance(response_data, list):
                    page_data = response_data
                elif isinstance(response_data, dict):
                    # Try common keys for data arrays
                    page_data = (response_data.get('data') or 
                               response_data.get('results') or 
                               response_data.get('validators') or
                               response_data.get('items') or [])
                else:
                    logger.warning(f"Unexpected response structure: {type(response_data)}")
                    break
                
                if not page_data:
                    logger.info("No more data to fetch")
                    break
                
                all_data.extend(page_data)
                logger.info(f"Fetched {len(page_data)} items, total: {len(all_data)}")
                
                # Check if we've reached the maximum pages limit
                if max_pages and page + 1 >= max_pages:
                    logger.info(f"Reached maximum pages limit: {max_pages}")
                    break
                
                # If we got less than page_size items, we've reached the end
                if len(page_data) < page_size:
                    logger.info("Reached end of data (partial page)")
                    break
                
                offset += page_size
                page += 1
                
                # Delay between pages to avoid rate limiting
                time.sleep(Config.API_DELAY_BETWEEN_PAGES)
                
            except Exception as e:
                logger.error(f"Error fetching page {page + 1}: {e}")
                break
        
        logger.info(f"Total items fetched: {len(all_data)}")
        return all_data


class ValidatorsAppClient(APIClient):
    """Client for validators.app API."""
    
    def __init__(self):
        headers = {}
        if Config.VALIDATORS_APP_API_KEY:
            headers['Token'] = Config.VALIDATORS_APP_API_KEY
        
        super().__init__(Config.VALIDATORS_APP_BASE_URL, headers)
    
    def get_validators(self, network: str = None) -> Dict[str, Any]:
        """Get all validators for a network."""
        network = network or Config.DEFAULT_NETWORK
        endpoint = f"validators/{network}.json"
        return self.get_json(endpoint)


class SolanaBeachClient(APIClient):
    """Client for Solana Beach API."""
    
    def __init__(self):
        headers = {}
        if Config.SOLANA_BEACH_API_KEY:
            headers['Authorization'] = f'Bearer {Config.SOLANA_BEACH_API_KEY}'
        
        super().__init__(Config.SOLANA_BEACH_BASE_URL, headers)
    
    def get_validators(self) -> list:
        """Get all validators."""
        return self.get_paginated_data('validators')


class SolanaCompassClient(APIClient):
    """Client for Solana Compass API."""
    
    def __init__(self):
        super().__init__(Config.SOLANA_COMPASS_BASE_URL)
    
    def get_epoch_performance(self, epoch: int, limit: int = 1000) -> list:
        """Get epoch performance data for a specific epoch."""
        endpoint = f"epoch-performance/{epoch}"
        return self.get_paginated_data(endpoint, params={'limit': limit})
