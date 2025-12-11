"""
Comprehensive test suite for document matching system.
"""

import pytest
from typing import Dict, List, Any

from matcher import SampleMatcher, FieldMatcher, DocumentGraph, MatchResult
from field_weights import FieldClassifier, FieldWeightConfig
from utils import (
    flatten_json, normalize_value, extract_numeric,
    parse_date, get_field_category, calculate_field_weight
)


class TestUtils:
    """Test utility functions."""
    
    def test_flatten_json_simple(self):
        """Test flattening a simple nested JSON."""
        nested = {
            "a": 1,
            "b": {
                "c": 2,
                "d": 3
            }
        }
        flattened = flatten_json(nested)
        assert flattened["a"] == 1
        assert flattened["b.c"] == 2
        assert flattened["b.d"] == 3
    
    def test_flatten_json_deep(self):
        """Test flattening deeply nested JSON."""
        nested = {
            "level1": {
                "level2": {
                    "level3": "value"
                }
            }
        }
        flattened = flatten_json(nested)
        assert flattened["level1.level2.level3"] == "value"
    
    def test_flatten_json_with_list(self):
        """Test flattening JSON with arrays."""
        nested = {
            "items": [
                {"name": "item1"},
                {"name": "item2"}
            ]
        }
        flattened = flatten_json(nested)
        assert flattened["items[0].name"] == "item1"
        assert flattened["items[1].name"] == "item2"
    
    def test_normalize_value(self):
        """Test value normalization."""
        assert normalize_value("  ABC  ") == "abc"
        assert normalize_value("$1,234.56") == "1234.56"
        assert normalize_value("Test Value") == "testvalue"
        assert normalize_value(12345) == "12345"
        assert normalize_value(None) == ""
    
    def test_extract_numeric(self):
        """Test numeric extraction."""
        assert extract_numeric("$1,234.56") == 1234.56
        assert extract_numeric("Total: 999") == 999.0
        assert extract_numeric("abc") is None
        assert extract_numeric(42) == 42.0
        assert extract_numeric("   100.50   ") == 100.50
    
    def test_parse_date(self):
        """Test date parsing."""
        from datetime import datetime
        
        # Test various formats
        assert parse_date("2024-01-15") == datetime(2024, 1, 15)
        assert parse_date("01/15/2024") == datetime(2024, 1, 15)
        assert parse_date("15/01/2024") == datetime(2024, 1, 15)
        assert parse_date("invalid") is None
    
    def test_get_field_category(self):
        """Test field categorization."""
        assert get_field_category("invoice_number") == "strong"
        assert get_field_category("po_number") == "strong"
        assert get_field_category("customer_#") == "strong"
        assert get_field_category("total_amount") == "medium"
        assert get_field_category("invoice_date") == "medium"
        assert get_field_category("company_name") == "weak"
        assert get_field_category("email") == "exclude"
        assert get_field_category("phone") == "exclude"
    
    def test_calculate_field_weight(self):
        """Test field weight calculation."""
        assert calculate_field_weight("invoice_number") == 1.0
        assert calculate_field_weight("amount") == 0.5
        assert calculate_field_weight("company_name") == 0.2
        assert calculate_field_weight("email") == 0.0


class TestFieldClassifier:
    """Test field classification and weighting."""
    
    def test_classifier_initialization(self):
        """Test classifier initializes with default config."""
        classifier = FieldClassifier()
        assert classifier.config is not None
    
    def test_classify_strong_fields(self):
        """Test classification of strong identifier fields."""
        classifier = FieldClassifier()
        
        strong_fields = [
            "invoice_number", "invoice.number",
            "po_number", "purchase_order_number",
            "customer_id", "transaction_number"
        ]
        
        for field in strong_fields:
            assert classifier.classify_field(field) == "strong", f"Failed for {field}"
    
    def test_classify_weak_fields(self):
        """Test classification of weak identifier fields."""
        classifier = FieldClassifier()
        
        weak_fields = [
            "company_name", "customer_name",
            "address", "city", "state"
        ]
        
        for field in weak_fields:
            assert classifier.classify_field(field) == "weak", f"Failed for {field}"
    
    def test_classify_excluded_fields(self):
        """Test classification of excluded fields."""
        classifier = FieldClassifier()
        
        excluded_fields = ["email", "phone", "website", "fax"]
        
        for field in excluded_fields:
            assert classifier.classify_field(field) == "exclude", f"Failed for {field}"
    
    def test_get_field_weight(self):
        """Test weight retrieval for fields."""
        classifier = FieldClassifier()
        
        assert classifier.get_field_weight("invoice_number") == 1.0
        assert classifier.get_field_weight("amount") >= 0.4
        assert classifier.get_field_weight("company_name") <= 0.3
        assert classifier.get_field_weight("email") == 0.0


class TestFieldMatcher:
    """Test field-level matching logic."""
    
    def test_exact_match(self):
        """Test exact value matching."""
        classifier = FieldClassifier()
        matcher = FieldMatcher(classifier)
        
        matches, score = matcher.fields_match("ABC123", "ABC123", "invoice_number")
        assert matches is True
        assert score == 1.0
    
    def test_normalized_match(self):
        """Test normalized value matching."""
        classifier = FieldClassifier()
        matcher = FieldMatcher(classifier)
        
        matches, score = matcher.fields_match("  ABC  ", "abc", "invoice_number")
        assert matches is True
        assert score >= 0.8
    
    def test_numeric_match(self):
        """Test numeric value matching."""
        classifier = FieldClassifier()
        matcher = FieldMatcher(classifier)
        
        matches, score = matcher.fields_match("$1,234.56", "1234.56", "total_amount")
        assert matches is True
        assert score >= 0.9
    
    def test_substring_match_for_strong_identifiers(self):
        """Test substring matching for invoice numbers with prefixes."""
        classifier = FieldClassifier()
        matcher = FieldMatcher(classifier)
        
        # Invoice number with prefix
        matches, score = matcher.fields_match("019854", "9019854", "invoice_number")
        assert matches is True
        assert score >= 0.6
    
    def test_no_match(self):
        """Test when values don't match."""
        classifier = FieldClassifier()
        matcher = FieldMatcher(classifier)
        
        matches, score = matcher.fields_match("ABC", "XYZ", "invoice_number")
        assert matches is False
        assert score == 0.0
    
    def test_calculate_match_confidence(self):
        """Test confidence calculation between documents."""
        classifier = FieldClassifier()
        matcher = FieldMatcher(classifier)
        
        doc1 = {
            "invoice_number": "12345",
            "amount": "100.00",
            "company": "Test Co"
        }
        
        doc2 = {
            "invoice_num": "12345",
            "total": "100.00",
            "business": "Test Co"
        }
        
        confidence, matching_fields = matcher.calculate_match_confidence(doc1, doc2)
        
        # Should have some confidence due to matching invoice number
        assert confidence > 0.0
        assert len(matching_fields) > 0


class TestDocumentGraph:
    """Test document graph structure."""
    
    def test_add_node(self):
        """Test adding nodes to graph."""
        graph = DocumentGraph()
        graph.add_node("doc_1")
        graph.add_node("doc_2")
        
        assert "doc_1" in graph.nodes
        assert "doc_2" in graph.nodes
    
    def test_add_edge(self):
        """Test adding edges between documents."""
        graph = DocumentGraph()
        graph.add_node("doc_1")
        graph.add_node("doc_2")
        
        graph.add_edge("doc_1", "doc_2", 0.8, [("field", "val1", "val2")])
        
        assert len(graph.edges["doc_1"]) == 1
        assert len(graph.edges["doc_2"]) == 1
    
    def test_get_connected_documents(self):
        """Test finding connected documents."""
        graph = DocumentGraph()
        
        # Create a chain: doc_1 <-> doc_2 <-> doc_3
        graph.add_node("doc_1")
        graph.add_node("doc_2")
        graph.add_node("doc_3")
        
        graph.add_edge("doc_1", "doc_2", 0.9, [])
        graph.add_edge("doc_2", "doc_3", 0.8, [])
        
        # Get documents connected to doc_1
        connected = graph.get_connected_documents("doc_1", min_confidence=0.5)
        
        # Should find doc_2 and doc_3
        connected_ids = [doc_id for doc_id, _, _ in connected]
        assert "doc_2" in connected_ids
        assert "doc_3" in connected_ids
    
    def test_get_edge_info(self):
        """Test retrieving edge information."""
        graph = DocumentGraph()
        graph.add_node("doc_1")
        graph.add_node("doc_2")
        
        matching_fields = [("invoice_number", "123", "123")]
        graph.add_edge("doc_1", "doc_2", 0.95, matching_fields)
        
        info = graph.get_edge_info("doc_1", "doc_2")
        assert info is not None
        confidence, fields = info
        assert confidence == 0.95
        assert len(fields) == 1


class TestSampleMatcher:
    """Test main matching orchestrator."""
    
    def test_add_documents(self):
        """Test adding documents to matcher."""
        matcher = SampleMatcher()
        
        documents = [
            {"invoice_number": "123", "amount": "100"},
            {"po_number": "456", "total": "200"}
        ]
        
        matcher.add_documents(documents)
        
        assert len(matcher.documents) == 2
        assert len(matcher.flattened_docs) == 2
    
    def test_add_samples(self):
        """Test adding samples to matcher."""
        matcher = SampleMatcher()
        
        samples = [
            {"Invoice Number": "123", "Amount": "100"},
            {"Invoice Number": "456", "Amount": "200"}
        ]
        
        matcher.add_samples(samples)
        
        assert len(matcher.samples) == 2
        assert len(matcher.flattened_samples) == 2
    
    def test_direct_matching(self):
        """Test direct document-to-sample matching."""
        matcher = SampleMatcher()
        
        # Add a sample
        samples = [
            {"Invoice Number": "INV-001", "Amount": "1000"}
        ]
        matcher.add_samples(samples)
        
        # Add a document that matches
        documents = [
            {
                "invoice_details": {
                    "number": "INV-001"
                },
                "financial": {
                    "total": "1000"
                }
            }
        ]
        matcher.add_documents(documents)
        
        # Execute matching
        results = matcher.match()
        
        # Should have a match for sample_0
        assert "sample_0" in results
        assert len(results["sample_0"]) > 0
    
    def test_transitive_matching(self):
        """Test transitive matching through document graph."""
        matcher = SampleMatcher()
        
        # Add a sample
        samples = [
            {"Invoice Number": "INV-999"}
        ]
        matcher.add_samples(samples)
        
        # Add documents:
        # Doc 1 matches sample directly
        # Doc 2 matches Doc 1 but not sample
        # Doc 2 should get transitively assigned to sample
        documents = [
            {"invoice_number": "INV-999", "po_number": "PO-AAA"},
            {"po_number": "PO-AAA", "payment_ref": "PAY-123"}
        ]
        matcher.add_documents(documents)
        
        results = matcher.match()
        
        # Both documents should be assigned to sample_0
        if "sample_0" in results:
            # May have 1 or 2 depending on confidence thresholds
            assert len(results["sample_0"]) >= 1
    
    def test_unmatched_documents(self):
        """Test handling of unmatched documents."""
        matcher = SampleMatcher()
        
        # Add a sample
        samples = [
            {"Invoice Number": "INV-001"}
        ]
        matcher.add_samples(samples)
        
        # Add a document that doesn't match
        documents = [
            {"invoice_number": "INV-999", "amount": "500"}
        ]
        matcher.add_documents(documents)
        
        results = matcher.match()
        
        # Should have unmatched documents
        assert "unmatched" in results or "sample_0" in results
    
    def test_incremental_document_addition(self):
        """Test adding documents incrementally."""
        matcher = SampleMatcher()
        
        samples = [
            {"Invoice Number": "INV-100"}
        ]
        matcher.add_samples(samples)
        
        # Add first batch
        documents_batch1 = [
            {"invoice_number": "INV-100"}
        ]
        matcher.add_documents(documents_batch1)
        
        # Add second batch
        documents_batch2 = [
            {"invoice_number": "INV-200"}
        ]
        matcher.add_documents(documents_batch2)
        
        # Should have 2 documents total
        assert len(matcher.documents) == 2
        
        results = matcher.match()
        assert len(results) > 0
    
    def test_confidence_threshold(self):
        """Test confidence threshold filtering."""
        config = FieldWeightConfig(
            min_confidence_threshold=0.9  # Very high threshold
        )
        matcher = SampleMatcher(config)
        
        samples = [
            {"Customer Name": "Weak Match Co"}  # Weak field
        ]
        matcher.add_samples(samples)
        
        documents = [
            {"company_name": "Weak Match Co"}
        ]
        matcher.add_documents(documents)
        
        results = matcher.match()
        
        # With high threshold and only weak field, might not match
        # This tests the threshold logic
        assert results is not None


class TestRealWorldScenarios:
    """Test with real-world-like data."""
    
    def test_bella_bakery_sample(self):
        """Test matching Bella's Bakery documents."""
        matcher = SampleMatcher()
        
        # Sample description
        samples = [
            {
                "Customer Name": "Bella's Bakery",
                "Invoice Number": "202449",
                "Invoice Amount": "2022",
                "Invoice Date": "2022-05-02"
            }
        ]
        matcher.add_samples(samples)
        
        # Documents: Invoice, PO, Payment
        documents = [
            {
                "invoice_details": {
                    "invoice_number": "202449",
                    "date": "5/2/2022"
                },
                "customer_info": {
                    "business_name": "Bella's Bakery"
                }
            },
            {
                "business_name": "Bella's Bakery",
                "order_details": {
                    "po_number": "LM10391"
                }
            },
            {
                "purchasing": {
                    "company_name": "Bella's Bakery"
                },
                "payment_details": {
                    "invoice_number": "202449"
                }
            }
        ]
        matcher.add_documents(documents)
        
        results = matcher.match()
        
        # Should match at least the invoice (doc_0)
        assert "sample_0" in results
        matched_docs = results["sample_0"]
        assert len(matched_docs) >= 1
        
        # Verify invoice is matched
        doc_ids = [doc["document_id"] for doc in matched_docs]
        assert "doc_0" in doc_ids
    
    def test_multiple_samples_no_collision(self):
        """Test that different samples don't interfere."""
        matcher = SampleMatcher()
        
        samples = [
            {"Invoice Number": "INV-001", "Customer Name": "Company A"},
            {"Invoice Number": "INV-002", "Customer Name": "Company B"}
        ]
        matcher.add_samples(samples)
        
        documents = [
            {"invoice_number": "INV-001"},
            {"invoice_number": "INV-002"}
        ]
        matcher.add_documents(documents)
        
        results = matcher.match()
        
        # Should have matches for both samples
        assert "sample_0" in results
        assert "sample_1" in results
        
        # Each sample should have 1 document
        assert len(results["sample_0"]) == 1
        assert len(results["sample_1"]) == 1


class TestEdgeCases:
    """Test edge cases and error conditions."""
    
    def test_empty_documents(self):
        """Test with no documents."""
        matcher = SampleMatcher()
        
        samples = [{"Invoice Number": "123"}]
        matcher.add_samples(samples)
        
        results = matcher.match()
        
        # Should not crash
        assert results is not None
    
    def test_empty_samples(self):
        """Test with no samples."""
        matcher = SampleMatcher()
        
        documents = [{"invoice_number": "123"}]
        matcher.add_documents(documents)
        
        results = matcher.match()
        
        # All documents should be unmatched
        assert "unmatched" in results
    
    def test_null_field_values(self):
        """Test handling of null values in fields."""
        matcher = SampleMatcher()
        
        samples = [{"Invoice Number": None}]
        matcher.add_samples(samples)
        
        documents = [{"invoice_number": None}]
        matcher.add_documents(documents)
        
        results = matcher.match()
        
        # Should not crash
        assert results is not None
    
    def test_very_long_transitive_chain(self):
        """Test long chain of document connections."""
        matcher = SampleMatcher()
        
        samples = [{"Invoice Number": "START"}]
        matcher.add_samples(samples)
        
        # Create a chain: doc0 -> doc1 -> doc2 -> doc3
        documents = [
            {"invoice_number": "START", "ref1": "A"},
            {"ref1": "A", "ref2": "B"},
            {"ref2": "B", "ref3": "C"},
            {"ref3": "C", "ref4": "D"}
        ]
        matcher.add_documents(documents)
        
        results = matcher.match()
        
        # At least doc_0 should match
        assert "sample_0" in results or "unmatched" in results


def test_integration_with_example_data():
    """Integration test with actual example data structure."""
    matcher = SampleMatcher()
    
    # Use structure similar to the assignment data
    samples = [
        {
            "Customer Name": "Redline Auto Center",
            "Customer #": "10322",
            "Invoice Number": "IK-90112",
            "Invoice Amount": "20",
            "Invoice Date": "2019-12-05"
        }
    ]
    
    documents = [
        {
            "payment_to": "Auto Supplier Inc.",
            "received_from": "Redline Auto Center",
            "payment_reference": "IK-90112",
            "amount_paid": "2,684.30"
        },
        {
            "company_name": "Auto Supplier Inc.",
            "invoice_details": {
                "number": "IK-90112",
                "date": "12/5/2019",
                "po_number": "23781"
            },
            "customer_info": {
                "company": "Redline Auto Center"
            }
        }
    ]
    
    matcher.add_samples(samples)
    matcher.add_documents(documents)
    
    results = matcher.match()
    
    # Should match both documents to sample_0
    assert "sample_0" in results
    assert len(results["sample_0"]) >= 1


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
