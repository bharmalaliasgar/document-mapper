# Document-to-Sample Matching System

A Python system that intelligently matches documents to samples (transaction groups) based on shared field values, with support for both direct and transitive matching through document relationship graphs.

## Overview

This system processes documents extracted as JSON (e.g., from LLM document parsing) and organizes them into transaction groups called "samples." Each sample represents related documents for a single transaction (e.g., Invoice + Purchase Order + Payment for one sale).

### Key Features

- **🎯 Intelligent Field Weighting**: Automatically prioritizes strong identifiers (invoice numbers, PO numbers) over weak ones (company names)
- **🔗 Graph-Based Transitive Matching**: Documents match through relationships (Doc A → Doc B → Sample)
- **📊 Confidence Scoring**: Every match includes a confidence score with explanations
- **📈 Visual Graph Output**: Generates visualization showing document relationships
- **🔄 Incremental Processing**: Handles documents arriving at different times
- **✅ Type-Safe**: Full type hints throughout for production quality

## Installation

```bash
# Clone the repository
git clone <repository-url>
cd document_matcher

# Install dependencies
pip install -r requirements.txt
```

## Quick Start

```bash
# Run the matching system
python main.py
```

This will:
1. Load sample descriptions from `data/sample_descriptions.json`
2. Load documents from `data/documents.json`
3. Execute the matching algorithm
4. Save results to `output/matched_samples.json`
5. Generate visualization at `output/document_graph.png`

## How It Works

### 1. Direct Matching

Documents are compared against sample descriptions using field-level matching:

```
Document Field: invoice_number = "202449"
Sample Field:   Invoice Number = "202449"
→ MATCH (confidence: 1.0, strong identifier)
```

### 2. Transitive Matching

Documents can match through other documents:

```
Doc1 (Invoice) ←→ Doc2 (PO) ←→ Doc3 (Payment)
                    ↓
                 Sample X

All three documents assigned to Sample X
```

### 3. Field Weighting

Fields are automatically weighted by importance:

- **Strong** (1.0): Invoice numbers, PO numbers, customer IDs, transaction references
- **Medium** (0.5): Amounts, dates, totals
- **Weak** (0.2): Company names, addresses (can appear in multiple transactions)
- **Excluded** (0.0): Emails, phone numbers, websites

### 4. Confidence Scoring

```
Confidence = Σ(field_weight × match_score) / Σ(field_weight)

Where:
- field_weight: Category weight (strong/medium/weak)
- match_score: 1.0 (exact), 0.9 (normalized), 0.7 (substring)
```

## Project Structure

```
document_matcher/
├── main.py                     # Entry point
├── matcher.py                  # Core matching engine
├── field_weights.py            # Field classification & weighting
├── utils.py                    # Utility functions
├── visualizer.py               # Graph visualization
├── test_matcher.py             # Test suite
├── requirements.txt            # Dependencies
├── data/
│   ├── sample_descriptions.json  # Sample definitions
│   └── documents.json            # Documents to match
└── output/
    ├── matched_samples.json      # Results (generated)
    └── document_graph.png        # Visualization (generated)
```

## Output Format

### Results JSON Structure

```json
{
  "statistics": {
    "total_documents": 20,
    "total_samples": 6,
    "matched_documents": 18,
    "unmatched_documents": 2,
    "match_rate": 90.0
  },
  "results": {
    "sample_0": {
      "sample_description": { ... },
      "matched_documents": [
        {
          "document_id": "doc_0",
          "document": { ... },
          "match_confidence": 0.875,
          "match_type": "direct",
          "matching_fields": [
            {
              "field": "invoice_number",
              "document_value": "202449",
              "reference_value": "202449"
            }
          ]
        }
      ]
    },
    "unmatched": [ ... ]
  }
}
```

## Configuration

Adjust matching behavior in `main.py`:

```python
config = FieldWeightConfig(
    min_confidence_threshold=0.3,      # Minimum confidence for direct matches
    min_transitive_confidence=0.25,    # Minimum confidence for transitive matches
    transitive_degradation=0.15        # Confidence loss per hop
)
```

## Testing

```bash
# Run all tests
pytest test_matcher.py -v

# Run with coverage
pytest test_matcher.py --cov=. --cov-report=html

# Run specific test
pytest test_matcher.py::test_direct_matching -v
```

## Example Usage

### Adding Documents Incrementally

```python
from matcher import SampleMatcher

matcher = SampleMatcher()
matcher.add_samples(sample_descriptions)

# Add initial batch
matcher.add_documents(documents_batch_1)

# Later, add more documents
matcher.add_documents(documents_batch_2)

# Re-run matching
results = matcher.match()
```

### Custom Field Weighting

```python
from field_weights import FieldWeightConfig

config = FieldWeightConfig(
    strong_weight=1.0,
    medium_weight=0.4,
    weak_weight=0.1,
    min_confidence_threshold=0.35
)

matcher = SampleMatcher(config)
```

## Design Decisions & Trade-offs

### Why Graph-Based Matching?

**Pros:**
- Handles complex transitive relationships
- Natural representation of document connections
- Easy to visualize and debug

**Cons:**
- More complex than simple pairwise matching
- Requires careful confidence degradation tuning

### Why Field Weighting vs ML?

**Pros:**
- Deterministic and explainable
- No training data required
- Fast execution (suitable for ~100 documents)
- Easy to tune and understand

**Cons:**
- Requires domain knowledge for field classification
- May miss subtle patterns ML would catch

### Why Confidence Thresholds?

**Pros:**
- Prevents false positives from weak matches
- Allows graceful degradation for transitive matches
- Provides quality control

**Cons:**
- Requires tuning for different document types
- May miss valid matches if threshold too high

## Edge Cases Handled

✅ Documents with no matches → placed in "unmatched" category  
✅ Similar company names in different transactions → weighted as weak identifiers  
✅ Invoice number variants (e.g., "019854" vs "9019854") → substring matching for strong identifiers  
✅ Amount formatting differences → numeric extraction and normalization  
✅ Date format variations → multi-format parsing  
✅ Transitive chains of 3+ documents → BFS graph traversal  
✅ Incremental document arrival → graph rebuilding  
✅ Ambiguous matches → highest confidence wins

## Known Limitations

- Field weighting is hardcoded; domain adaptation requires code changes
- No fuzzy string matching (e.g., "Titan Industries" vs "Titan Heavy Industries")
- Assumes JSON structure is relatively flat (though nested JSONs are flattened)
- Graph visualization can become cluttered with >50 documents

## Future Enhancements

1. **Adaptive Field Weighting**: Learn field importance from historical matches
2. **Fuzzy Matching**: Add Levenshtein distance for approximate string matching
3. **Conflict Resolution**: Handle cases where one document could match multiple samples
4. **Performance Optimization**: Add caching for large document sets (>1000)
5. **Interactive Visualization**: Web-based graph explorer
6. **API Endpoint**: REST API for integration with other systems


Created for interview assignment - Document Matching System
