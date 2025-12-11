"""
Field weight configuration for intelligent document matching.
"""

from typing import Dict, Set
from dataclasses import dataclass


@dataclass
class FieldWeightConfig:
    """Configuration for field weights and matching thresholds."""
    
    # Minimum confidence score to consider a match valid
    min_confidence_threshold: float = 0.3
    
    # Minimum confidence for transitive matches
    min_transitive_confidence: float = 0.25
    
    # How much confidence degrades per transitive hop
    transitive_degradation: float = 0.15
    
    # Field weights by category
    strong_weight: float = 1.0
    medium_weight: float = 0.5
    weak_weight: float = 0.2
    
    # Fields to always exclude from matching
    excluded_fields: Set[str] = None
    
    def __post_init__(self):
        if self.excluded_fields is None:
            self.excluded_fields = {
                'website', 'email', 'phone', 'fax',
                'page', 'title', 'document_type'
            }
    
    def get_weight_for_category(self, category: str) -> float:
        """Get the weight for a field category."""
        weights = {
            'strong': self.strong_weight,
            'medium': self.medium_weight,
            'weak': self.weak_weight,
            'exclude': 0.0
        }
        return weights.get(category, self.medium_weight)


class FieldClassifier:
    """Classifies fields based on naming patterns."""
    
    def __init__(self, config: FieldWeightConfig = None):
        self.config = config or FieldWeightConfig()
        
        # Define field patterns for classification
        self.strong_patterns = {
            'invoice_number', 'invoice.number', 'invoicenumber',
            'po_number', 'po.number', 'ponumber', 'purchase_order_number',
            'customer_#', 'customer.#', 'customer_id',
            'transaction_number', 'reference_number', 'check_number',
            'bill_of_lading_number', 'receipt_number',
            'account_number', 'routing_number', 'swift_code',
            'transfer_reference', 'payment_reference'
        }
        
        self.medium_patterns = {
            'amount', 'total', 'subtotal', 'balance',
            'date', 'payment', 'paid', 'tax',
            'shipping', 'discount'
        }
        
        self.weak_patterns = {
            'name', 'company', 'business', 'address',
            'city', 'state', 'zip', 'street', 'location',
            'contact', 'person', 'vendor', 'customer',
            'client', 'salesperson'
        }
    
    def classify_field(self, field_name: str) -> str:
        """
        Classify a field name into a category.
        
        Args:
            field_name: The field name to classify
        
        Returns:
            Category: 'strong', 'medium', 'weak', or 'exclude'
        """
        field_lower = field_name.lower().replace('_', '').replace('.', '').replace('[', '').replace(']', '')
        
        # Check if field should be excluded
        for excluded in self.config.excluded_fields:
            if excluded.lower() in field_lower:
                return 'exclude'
        
        # Check strong patterns
        for pattern in self.strong_patterns:
            pattern_clean = pattern.replace('_', '').replace('.', '')
            if pattern_clean in field_lower:
                return 'strong'
        
        # Check medium patterns
        for pattern in self.medium_patterns:
            if pattern in field_lower:
                return 'medium'
        
        # Check weak patterns
        for pattern in self.weak_patterns:
            if pattern in field_lower:
                return 'weak'
        
        # Default to medium
        return 'medium'
    
    def get_field_weight(self, field_name: str) -> float:
        """
        Get the weight for a specific field.
        
        Args:
            field_name: The field name
        
        Returns:
            Weight value (0.0 to 1.0)
        """
        category = self.classify_field(field_name)
        return self.config.get_weight_for_category(category)
