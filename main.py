"""
Main execution script for document-to-sample matching.

This script loads sample descriptions and documents from JSON files,
executes the matching algorithm, and outputs results with visualizations.
"""

import json
import os
import sys
from typing import Dict, Any
import logging

from matcher import SampleMatcher
from field_weights import FieldWeightConfig
from visualizer import DocumentGraphVisualizer, VISUALIZATION_AVAILABLE


# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    datefmt='%H:%M:%S'
)
logger = logging.getLogger(__name__)


def load_json_file(filepath: str) -> Any:
    """Load and parse a JSON file."""
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            return json.load(f)
    except FileNotFoundError:
        logger.error(f"File not found: {filepath}")
        sys.exit(1)
    except json.JSONDecodeError as e:
        logger.error(f"Invalid JSON in {filepath}: {e}")
        sys.exit(1)


def save_json_file(filepath: str, data: Any, indent: int = 2):
    """Save data to a JSON file."""
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=indent, ensure_ascii=False)
    logger.info(f"Results saved to: {filepath}")


def print_statistics(results: Dict[str, Any]):
    """Print matching statistics."""
    stats = results.get('statistics', {})
    
    print("\n" + "="*60)
    print("MATCHING STATISTICS")
    print("="*60)
    print(f"Total Documents:       {stats.get('total_documents', 0)}")
    print(f"Total Samples:         {stats.get('total_samples', 0)}")
    print(f"Matched Documents:     {stats.get('matched_documents', 0)}")
    print(f"Unmatched Documents:   {stats.get('unmatched_documents', 0)}")
    print(f"Match Rate:            {stats.get('match_rate', 0)}%")
    print("="*60 + "\n")


def print_sample_summary(results: Dict[str, Any]):
    """Print summary of matches per sample."""
    print("SAMPLE MATCHING SUMMARY")
    print("="*60)
    
    for sample_id, data in results.get('results', {}).items():
        if sample_id == 'unmatched':
            print(f"\n{sample_id.upper()}: {len(data)} documents")
            continue
        
        sample_desc = data.get('sample_description', {})
        matched_docs = data.get('matched_documents', [])
        
        print(f"\n{sample_id.upper()}:")
        print(f"  Customer: {sample_desc.get('Customer Name', 'N/A')}")
        print(f"  Invoice#: {sample_desc.get('Invoice Number', 'N/A')}")
        print(f"  Amount:   ${sample_desc.get('Invoice Amount', 'N/A')}")
        print(f"  Date:     {sample_desc.get('Invoice Date', 'N/A')}")
        print(f"  Matched:  {len(matched_docs)} documents")
        
        # Show document types and confidence
        for doc in matched_docs:
            doc_id = doc.get('document_id', 'unknown')
            confidence = doc.get('match_confidence', 0)
            match_type = doc.get('match_type', 'unknown')
            
            # Try to determine document type
            original_doc = doc.get('document', {})
            doc_type = 'unknown'
            if 'invoice_details' in original_doc or 'invoice_number' in original_doc:
                doc_type = 'invoice'
            elif 'purchase_order' in original_doc or 'purchase_order_number' in original_doc or 'po_number' in original_doc:
                doc_type = 'purchase_order'
            elif 'payment_details' in original_doc or 'remittance_date' in original_doc:
                doc_type = 'payment/remittance'
            elif 'bill_of_lading_number' in original_doc:
                doc_type = 'bill_of_lading'
            elif 'check_number' in original_doc:
                doc_type = 'check'
            elif 'transfer_reference' in original_doc:
                doc_type = 'wire_transfer'
            
            print(f"    - {doc_id}: {doc_type} ({match_type}, confidence: {confidence:.3f})")
    
    print("="*60 + "\n")


def main():
    """Main execution function."""
    print("\n" + "="*60)
    print("DOCUMENT-TO-SAMPLE MATCHING SYSTEM")
    print("="*60 + "\n")
    
    # File paths
    samples_file = 'data/sample_descriptions.json'
    documents_file = 'data/documents.json'
    output_file = 'output/matched_samples.json'
    viz_file = 'output/document_graph.png'
    
    # Load data
    logger.info("Loading sample descriptions...")
    samples = load_json_file(samples_file)
    logger.info(f"Loaded {len(samples)} samples")
    
    logger.info("Loading documents...")
    documents = load_json_file(documents_file)
    logger.info(f"Loaded {len(documents)} documents")
    
    # Configure matching
    config = FieldWeightConfig(
        min_confidence_threshold=0.3,
        min_transitive_confidence=0.25,
        transitive_degradation=0.15
    )
    
    # Initialize matcher
    logger.info("\nInitializing matcher...")
    matcher = SampleMatcher(config)
    
    # Add data
    logger.info("Adding samples to matcher...")
    matcher.add_samples(samples)
    
    logger.info("Adding documents to matcher...")
    matcher.add_documents(documents)
    
    # Execute matching
    logger.info("\nExecuting matching algorithm...")
    logger.info("Phase 1: Building document-to-document graph...")
    logger.info("Phase 2: Direct document-to-sample matching...")
    logger.info("Phase 3: Transitive matching through graph...")
    
    results = matcher.get_results_json()
    
    # Save results
    logger.info("\nSaving results...")
    save_json_file(output_file, results)
    
    # Print statistics
    print_statistics(results)
    print_sample_summary(results)
    
    # Generate visualization
    if VISUALIZATION_AVAILABLE:
        logger.info("Generating graph visualization...")
        try:
            visualizer = DocumentGraphVisualizer(matcher)
            visualizer.visualize(output_path=viz_file)
            
            # Print graph stats
            stats = visualizer.get_graph_stats()
            print("GRAPH STATISTICS")
            print("="*60)
            print(f"Nodes:              {stats['num_nodes']}")
            print(f"Edges:              {stats['num_edges']}")
            print(f"Direct Matches:     {stats['num_direct_matches']}")
            print(f"Transitive Matches: {stats['num_transitive_matches']}")
            print(f"Unmatched:          {stats['num_unmatched']}")
            print("="*60 + "\n")
        except Exception as e:
            logger.warning(f"Visualization failed: {e}")
    else:
        logger.warning("Visualization not available (install networkx and matplotlib)")
    
    # Success message
    print("\n" + "="*60)
    print("MATCHING COMPLETE")
    print("="*60)
    print(f"\nResults saved to: {output_file}")
    if VISUALIZATION_AVAILABLE:
        print(f"Graph visualization: {viz_file}")
    print("\nYou can now review the matched samples in the output file.")
    print("="*60 + "\n")


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print("\n\nExecution interrupted by user.")
        sys.exit(0)
    except Exception as e:
        logger.error(f"Unexpected error: {e}", exc_info=True)
        sys.exit(1)
