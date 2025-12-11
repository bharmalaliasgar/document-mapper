"""
Utility functions for document processing and field normalization.
"""

from typing import Any, Dict, Optional, List
from datetime import datetime
import re


def flatten_json(obj: Dict[str, Any], parent_key: str = '', sep: str = '.') -> Dict[str, Any]:
    """
    Flatten a nested JSON object into a single-level dictionary with dot notation keys.
    
    Args:
        obj: The nested dictionary to flatten
        parent_key: Used for recursion to track the parent key path
        sep: Separator to use between nested keys (default: '.')
    
    Returns:
        Flattened dictionary with dot-notation keys
    
    Example:
        {"a": {"b": 1, "c": 2}} -> {"a.b": 1, "a.c": 2}
    """
    items: List[tuple] = []
    
    for k, v in obj.items():
        new_key = f"{parent_key}{sep}{k}" if parent_key else k
        
        if isinstance(v, dict):
            items.extend(flatten_json(v, new_key, sep=sep).items())
        elif isinstance(v, list):
            # Handle lists by indexing them
            for i, item in enumerate(v):
                if isinstance(item, dict):
                    items.extend(flatten_json(item, f"{new_key}[{i}]", sep=sep).items())
                else:
                    items.append((f"{new_key}[{i}]", item))
        else:
            items.append((new_key, v))
    
    return dict(items)


def normalize_value(value: Any) -> str:
    """
    Normalize a value for comparison by converting to lowercase string and removing whitespace.
    
    Args:
        value: The value to normalize
    
    Returns:
        Normalized string representation
    """
    if value is None:
        return ""
    
    # Convert to string
    str_value = str(value)
    
    # Remove common prefixes/suffixes and normalize
    str_value = str_value.strip().lower()
    
    # Remove currency symbols and common formatting
    str_value = str_value.replace('$', '').replace(',', '').replace(' ', '')
    
    return str_value


def extract_numeric(value: str) -> Optional[float]:
    """
    Extract a numeric value from a string, handling various formats.
    
    Args:
        value: String potentially containing a number
    
    Returns:
        Extracted float value or None if no number found
    """
    if isinstance(value, (int, float)):
        return float(value)
    
    if not isinstance(value, str):
        return None
    
    # Remove currency symbols, commas, and whitespace
    cleaned = value.strip().replace('$', '').replace(',', '').replace(' ', '')
    
    # Try to extract number
    match = re.search(r'-?\d+\.?\d*', cleaned)
    if match:
        try:
            return float(match.group())
        except ValueError:
            return None
    
    return None


def parse_date(value: str) -> Optional[datetime]:
    """
    Parse a date string in various common formats.
    
    Args:
        value: String containing a date
    
    Returns:
        Parsed datetime object or None if parsing fails
    """
    if not isinstance(value, str):
        return None
    
    # Common date formats to try
    date_formats = [
        '%Y-%m-%d',
        '%m/%d/%Y',
        '%d/%m/%Y',
        '%m-%d-%Y',
        '%Y/%m/%d',
        '%m/%d/%y',
        '%d/%m/%y',
        '%Y.%m.%d',
        '%m.%d.%Y',
        '%d.%m.%Y',
    ]
    
    for fmt in date_formats:
        try:
            return datetime.strptime(value.strip(), fmt)
        except ValueError:
            continue
    
    return None


def is_likely_identifier(field_name: str, value: Any) -> bool:
    """
    Determine if a field is likely to be a unique identifier based on its name and value.
    
    Args:
        field_name: Name of the field
        value: Value of the field
    
    Returns:
        True if this field is likely a unique identifier
    """
    # Convert to lowercase for comparison
    field_lower = field_name.lower()
    
    # Strong identifier patterns
    strong_patterns = [
        'id', 'number', 'invoice', 'po', 'purchase_order',
        'transaction', 'reference', 'account', 'customer_#',
        'bill_of_lading', 'check', 'receipt'
    ]
    
    # Check if any pattern is in the field name
    for pattern in strong_patterns:
        if pattern in field_lower:
            return True
    
    return False


def get_field_category(field_name: str) -> str:
    """
    Categorize a field based on its name to determine matching strength.
    
    Args:
        field_name: Name of the field
    
    Returns:
        Category: 'strong', 'medium', 'weak', or 'exclude'
    """
    field_lower = field_name.lower()
    
    # Fields to exclude from matching (too generic or unreliable)
    exclude_patterns = ['website', 'email', 'phone', 'fax', 'page', 'title', 'document']
    for pattern in exclude_patterns:
        if pattern in field_lower:
            return 'exclude'
    
    # Strong identifiers (unique transaction IDs)
    strong_patterns = [
        'invoice_number', 'invoice.number', 'invoicenumber',
        'po_number', 'po.number', 'ponumber', 'purchase_order',
        'customer_#', 'customer.#', 'customer_id', 'customer#',
        'transaction', 'reference', 'check_number',
        'bill_of_lading', 'receipt_number', 'account_number',
        'routing_number', 'swift', 'transfer'
    ]
    
    for pattern in strong_patterns:
        if pattern in field_lower.replace('_', '').replace('.', ''):
            return 'strong'
    
    # Medium identifiers (specific but may repeat)
    medium_patterns = [
        'amount', 'total', 'subtotal', 'balance',
        'date', 'payment', 'paid'
    ]
    
    for pattern in medium_patterns:
        if pattern in field_lower:
            return 'medium'
    
    # Weak identifiers (can appear in multiple unrelated transactions)
    weak_patterns = [
        'name', 'company', 'business', 'address',
        'city', 'state', 'zip', 'street', 'location',
        'contact', 'person', 'vendor', 'customer', 'client'
    ]
    
    for pattern in weak_patterns:
        if pattern in field_lower:
            return 'weak'
    
    # Default to medium for unknown fields
    return 'medium'


def calculate_field_weight(field_name: str) -> float:
    """
    Calculate the weight of a field for matching purposes.
    
    Args:
        field_name: Name of the field
    
    Returns:
        Weight value (0.0 to 1.0)
    """
    category = get_field_category(field_name)
    
    weights = {
        'strong': 1.0,
        'medium': 0.5,
        'weak': 0.2,
        'exclude': 0.0
    }
    
    return weights.get(category, 0.5)
