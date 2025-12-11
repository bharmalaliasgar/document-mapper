"""
Core document matching engine with graph-based transitive matching.
"""

from typing import Any, Dict, List, Optional, Set, Tuple
from dataclasses import dataclass, field
from collections import defaultdict, deque
import logging

from utils import flatten_json, normalize_value, extract_numeric, parse_date
from field_weights import FieldClassifier, FieldWeightConfig


logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
logger = logging.getLogger(__name__)


@dataclass
class MatchResult:
    """Represents a match between a document and a sample."""
    document_id: str
    sample_id: Optional[str]
    confidence: float
    matching_fields: List[Tuple[str, Any, Any]]  # (field_name, doc_value, sample_value)
    match_type: str  # 'direct' or 'transitive'
    transitive_path: List[str] = field(default_factory=list)  # For transitive matches
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation."""
        return {
            'document_id': self.document_id,
            'sample_id': self.sample_id,
            'confidence': round(self.confidence, 3),
            'match_type': self.match_type,
            'matching_fields': [
                {
                    'field': f,
                    'document_value': str(dv),
                    'sample_value': str(sv)
                } for f, dv, sv in self.matching_fields
            ],
            'transitive_path': self.transitive_path if self.transitive_path else None
        }


class FieldMatcher:
    """Handles field-level value comparison and scoring."""
    
    def __init__(self, classifier: FieldClassifier):
        self.classifier = classifier
    
    def fields_match(self, value1: Any, value2: Any, field_name: str) -> Tuple[bool, float]:
        """
        Check if two field values match.
        
        Args:
            value1: First value
            value2: Second value
            field_name: Name of the field being compared
        
        Returns:
            Tuple of (match_found, match_score)
            match_score is 1.0 for exact match, 0.8 for normalized match, 0.0 for no match
        """
        if value1 is None or value2 is None:
            return False, 0.0
        
        # Exact match
        if value1 == value2:
            return True, 1.0
        
        # Normalized string comparison
        norm1 = normalize_value(value1)
        norm2 = normalize_value(value2)
        
        if norm1 and norm2 and norm1 == norm2:
            return True, 0.9
        
        # For numeric fields, try numeric comparison
        if 'amount' in field_name.lower() or 'total' in field_name.lower() or 'balance' in field_name.lower():
            num1 = extract_numeric(str(value1))
            num2 = extract_numeric(str(value2))
            if num1 is not None and num2 is not None:
                # Allow small differences for rounding
                if abs(num1 - num2) < 0.01:
                    return True, 1.0
                # Check if they're within 1% (for different formatting)
                if abs(num1 - num2) / max(abs(num1), abs(num2)) < 0.01:
                    return True, 0.95
        
        # For date fields, try date comparison
        if 'date' in field_name.lower():
            date1 = parse_date(str(value1))
            date2 = parse_date(str(value2))
            if date1 and date2 and date1 == date2:
                return True, 1.0
        
        # Check if one is a substring of the other (for invoice numbers with prefixes)
        if norm1 in norm2 or norm2 in norm1:
            # Only count this for strong identifiers
            if self.classifier.classify_field(field_name) == 'strong':
                return True, 0.7
        
        return False, 0.0
    
    def calculate_match_confidence(
        self,
        doc_fields: Dict[str, Any],
        ref_fields: Dict[str, Any]
    ) -> Tuple[float, List[Tuple[str, Any, Any]]]:
        """
        Calculate confidence score for a document matching a reference.
        
        Args:
            doc_fields: Flattened document fields
            ref_fields: Flattened reference fields (sample or another document)
        
        Returns:
            Tuple of (confidence_score, list_of_matching_fields)
        """
        total_weight = 0.0
        weighted_score = 0.0
        matching_fields = []
        
        # Compare all fields
        for field_name, doc_value in doc_fields.items():
            # Get field weight
            field_weight = self.classifier.get_field_weight(field_name)
            
            if field_weight == 0.0:  # Excluded field
                continue
            
            # Check against all reference fields
            for ref_field_name, ref_value in ref_fields.items():
                # Fields must have similar names or values
                matches, match_score = self.fields_match(doc_value, ref_value, field_name)
                
                if matches:
                    contribution = field_weight * match_score
                    weighted_score += contribution
                    total_weight += field_weight
                    matching_fields.append((field_name, doc_value, ref_value))
                    break  # Found a match for this field
        
        # Calculate final confidence (0.0 to 1.0)
        if total_weight == 0:
            return 0.0, []
        
        confidence = min(1.0, weighted_score / total_weight)
        return confidence, matching_fields


class DocumentGraph:
    """Graph structure for document relationships."""
    
    def __init__(self):
        self.edges: Dict[str, List[Tuple[str, float, List[Tuple[str, Any, Any]]]]] = defaultdict(list)
        # edges[doc_id] = [(connected_doc_id, confidence, matching_fields), ...]
        self.nodes: Set[str] = set()
    
    def add_node(self, doc_id: str):
        """Add a document node to the graph."""
        self.nodes.add(doc_id)
    
    def add_edge(
        self,
        doc_id1: str,
        doc_id2: str,
        confidence: float,
        matching_fields: List[Tuple[str, Any, Any]]
    ):
        """Add an edge between two documents."""
        self.edges[doc_id1].append((doc_id2, confidence, matching_fields))
        self.edges[doc_id2].append((doc_id1, confidence, matching_fields))
    
    def get_connected_documents(
        self,
        doc_id: str,
        min_confidence: float = 0.0
    ) -> List[Tuple[str, float, List[str]]]:
        """
        Get all documents connected to the given document via BFS.
        
        Args:
            doc_id: Starting document ID
            min_confidence: Minimum edge confidence to follow
        
        Returns:
            List of (connected_doc_id, path_confidence, path) tuples
        """
        visited = {doc_id}
        queue = deque([(doc_id, 1.0, [doc_id])])
        connected = []
        
        while queue:
            current_id, path_confidence, path = queue.popleft()
            
            for neighbor_id, edge_confidence, _ in self.edges[current_id]:
                if neighbor_id not in visited:
                    new_confidence = path_confidence * edge_confidence
                    
                    if new_confidence >= min_confidence:
                        visited.add(neighbor_id)
                        new_path = path + [neighbor_id]
                        connected.append((neighbor_id, new_confidence, new_path))
                        queue.append((neighbor_id, new_confidence, new_path))
        
        return connected
    
    def get_edge_info(self, doc_id1: str, doc_id2: str) -> Optional[Tuple[float, List[Tuple[str, Any, Any]]]]:
        """Get edge information between two documents."""
        for neighbor_id, confidence, matching_fields in self.edges[doc_id1]:
            if neighbor_id == doc_id2:
                return confidence, matching_fields
        return None


class SampleMatcher:
    """Main orchestrator for document-to-sample matching."""
    
    def __init__(self, config: FieldWeightConfig = None):
        self.config = config or FieldWeightConfig()
        self.classifier = FieldClassifier(self.config)
        self.field_matcher = FieldMatcher(self.classifier)
        
        self.documents: Dict[str, Dict[str, Any]] = {}  # doc_id -> original document
        self.flattened_docs: Dict[str, Dict[str, Any]] = {}  # doc_id -> flattened fields
        self.samples: Dict[str, Dict[str, Any]] = {}  # sample_id -> sample description
        self.flattened_samples: Dict[str, Dict[str, Any]] = {}  # sample_id -> flattened fields
        
        self.document_graph = DocumentGraph()
        self.match_results: Dict[str, MatchResult] = {}  # doc_id -> MatchResult
    
    def add_documents(self, documents: List[Dict[str, Any]]):
        """
        Add documents to the matching system.
        
        Args:
            documents: List of document dictionaries
        """
        for i, doc in enumerate(documents):
            doc_id = f"doc_{len(self.documents) + i}"
            self.documents[doc_id] = doc
            self.flattened_docs[doc_id] = flatten_json(doc)
            self.document_graph.add_node(doc_id)
        
        logger.info(f"Added {len(documents)} documents. Total: {len(self.documents)}")
        
        # Rebuild document-to-document relationships
        self._build_document_graph()
    
    def add_samples(self, samples: List[Dict[str, Any]]):
        """
        Add sample descriptions to match against.
        
        Args:
            samples: List of sample description dictionaries
        """
        for i, sample in enumerate(samples):
            sample_id = f"sample_{i}"
            self.samples[sample_id] = sample
            self.flattened_samples[sample_id] = flatten_json(sample)
        
        logger.info(f"Added {len(samples)} samples. Total: {len(self.samples)}")
    
    def _build_document_graph(self):
        """Build graph of document-to-document relationships."""
        doc_ids = list(self.flattened_docs.keys())
        
        for i, doc_id1 in enumerate(doc_ids):
            for doc_id2 in doc_ids[i+1:]:
                confidence, matching_fields = self.field_matcher.calculate_match_confidence(
                    self.flattened_docs[doc_id1],
                    self.flattened_docs[doc_id2]
                )
                
                if confidence >= self.config.min_confidence_threshold:
                    self.document_graph.add_edge(doc_id1, doc_id2, confidence, matching_fields)
                    logger.debug(f"Connected {doc_id1} <-> {doc_id2} (confidence: {confidence:.3f})")
    
    def match(self) -> Dict[str, List[Dict[str, Any]]]:
        """
        Execute the matching algorithm.
        
        Returns:
            Dictionary mapping sample_ids to lists of matched documents
        """
        self.match_results = {}
        matched_docs = set()
        
        # Phase 1: Direct document-to-sample matching
        for doc_id, doc_fields in self.flattened_docs.items():
            best_match: Optional[MatchResult] = None
            
            for sample_id, sample_fields in self.flattened_samples.items():
                confidence, matching_fields = self.field_matcher.calculate_match_confidence(
                    doc_fields,
                    sample_fields
                )
                
                if confidence >= self.config.min_confidence_threshold:
                    match = MatchResult(
                        document_id=doc_id,
                        sample_id=sample_id,
                        confidence=confidence,
                        matching_fields=matching_fields,
                        match_type='direct'
                    )
                    
                    if best_match is None or confidence > best_match.confidence:
                        best_match = match
            
            if best_match:
                self.match_results[doc_id] = best_match
                matched_docs.add(doc_id)
                logger.info(f"{doc_id} matched to {best_match.sample_id} (direct, confidence: {best_match.confidence:.3f})")
        
        # Phase 2: Transitive matching through document graph
        unmatched_docs = set(self.flattened_docs.keys()) - matched_docs
        
        for doc_id in unmatched_docs:
            connected = self.document_graph.get_connected_documents(
                doc_id,
                min_confidence=self.config.min_transitive_confidence
            )
            
            # Find if any connected document has a sample match
            for connected_doc_id, path_confidence, path in connected:
                if connected_doc_id in self.match_results:
                    # Get the sample assignment from the connected document
                    connected_match = self.match_results[connected_doc_id]
                    
                    # Calculate transitive confidence
                    transitive_confidence = path_confidence * connected_match.confidence
                    transitive_confidence -= len(path) * self.config.transitive_degradation
                    transitive_confidence = max(0, transitive_confidence)
                    
                    if transitive_confidence >= self.config.min_transitive_confidence:
                        # Get the matching fields from the direct connection
                        edge_info = self.document_graph.get_edge_info(doc_id, path[1] if len(path) > 1 else connected_doc_id)
                        matching_fields = edge_info[1] if edge_info else []
                        
                        match = MatchResult(
                            document_id=doc_id,
                            sample_id=connected_match.sample_id,
                            confidence=transitive_confidence,
                            matching_fields=matching_fields,
                            match_type='transitive',
                            transitive_path=path
                        )
                        
                        # Only assign if this is the best transitive match found
                        if doc_id not in self.match_results or transitive_confidence > self.match_results[doc_id].confidence:
                            self.match_results[doc_id] = match
                            logger.info(f"{doc_id} matched to {match.sample_id} (transitive via {' -> '.join(path)}, confidence: {match.confidence:.3f})")
                        
                        break  # Take first valid transitive match
        
        # Organize results by sample
        results_by_sample: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        
        for doc_id, match in self.match_results.items():
            if match.sample_id:
                doc_with_metadata = {
                    'document_id': doc_id,
                    'document': self.documents[doc_id],
                    'match_confidence': round(match.confidence, 3),
                    'match_type': match.match_type,
                    'matching_fields': [
                        {'field': f, 'document_value': str(dv), 'reference_value': str(sv)}
                        for f, dv, sv in match.matching_fields
                    ]
                }
                
                if match.transitive_path:
                    doc_with_metadata['transitive_path'] = match.transitive_path
                
                results_by_sample[match.sample_id].append(doc_with_metadata)
        
        # Add unmatched documents
        unmatched = []
        for doc_id in self.documents.keys():
            if doc_id not in self.match_results:
                unmatched.append({
                    'document_id': doc_id,
                    'document': self.documents[doc_id]
                })
        
        if unmatched:
            results_by_sample['unmatched'] = unmatched
        
        return dict(results_by_sample)
    
    def get_results_json(self) -> Dict[str, Any]:
        """
        Get results in JSON format with metadata.
        
        Returns:
            Dictionary with matching results and statistics
        """
        results = self.match()
        
        # Calculate statistics
        total_docs = len(self.documents)
        matched_docs = sum(len(docs) for sample_id, docs in results.items() if sample_id != 'unmatched')
        unmatched_docs = len(results.get('unmatched', []))
        
        # Add sample descriptions to results
        results_with_descriptions = {}
        for sample_id, docs in results.items():
            if sample_id != 'unmatched':
                results_with_descriptions[sample_id] = {
                    'sample_description': self.samples.get(sample_id, {}),
                    'matched_documents': docs
                }
            else:
                results_with_descriptions[sample_id] = docs
        
        return {
            'statistics': {
                'total_documents': total_docs,
                'total_samples': len(self.samples),
                'matched_documents': matched_docs,
                'unmatched_documents': unmatched_docs,
                'match_rate': round(matched_docs / total_docs * 100, 1) if total_docs > 0 else 0
            },
            'results': results_with_descriptions
        }
