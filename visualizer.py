"""
Graph visualization for document relationships.
"""

from typing import Dict, List, Any, Optional
import os

try:
    import networkx as nx
    import matplotlib.pyplot as plt
    import matplotlib.patches as mpatches
    VISUALIZATION_AVAILABLE = True
except ImportError:
    VISUALIZATION_AVAILABLE = False
    print("Warning: networkx and matplotlib not available. Graph visualization disabled.")

from matcher import SampleMatcher, MatchResult


class DocumentGraphVisualizer:
    """Visualizes document relationships and sample assignments."""
    
    def __init__(self, matcher: SampleMatcher):
        if not VISUALIZATION_AVAILABLE:
            raise ImportError("networkx and matplotlib required for visualization")
        
        self.matcher = matcher
        self.graph = nx.Graph()
        self.pos = None
    
    def build_visualization_graph(self):
        """Build a NetworkX graph from the document matcher."""
        # Add document nodes
        for doc_id in self.matcher.documents.keys():
            # Color by sample assignment
            if doc_id in self.matcher.match_results:
                match = self.matcher.match_results[doc_id]
                self.graph.add_node(
                    doc_id,
                    node_type='document',
                    sample=match.sample_id,
                    match_type=match.match_type,
                    confidence=match.confidence
                )
            else:
                self.graph.add_node(
                    doc_id,
                    node_type='document',
                    sample='unmatched',
                    match_type='none',
                    confidence=0.0
                )
        
        # Add sample nodes
        for sample_id in self.matcher.samples.keys():
            self.graph.add_node(
                sample_id,
                node_type='sample'
            )
        
        # Add edges between documents
        for doc_id, neighbors in self.matcher.document_graph.edges.items():
            for neighbor_id, confidence, _ in neighbors:
                if not self.graph.has_edge(doc_id, neighbor_id):
                    self.graph.add_edge(
                        doc_id,
                        neighbor_id,
                        weight=confidence,
                        edge_type='document-document'
                    )
        
        # Add edges from documents to samples
        for doc_id, match in self.matcher.match_results.items():
            if match.sample_id and match.match_type == 'direct':
                self.graph.add_edge(
                    doc_id,
                    match.sample_id,
                    weight=match.confidence,
                    edge_type='document-sample'
                )
    
    def visualize(
        self,
        output_path: str = 'output/document_graph.png',
        figsize: tuple = (20, 16),
        dpi: int = 300
    ):
        """
        Create and save a visualization of the document graph.
        
        Args:
            output_path: Path to save the visualization
            figsize: Figure size in inches
            dpi: Resolution for the saved image
        """
        if not VISUALIZATION_AVAILABLE:
            print("Visualization not available. Install networkx and matplotlib.")
            return
        
        self.build_visualization_graph()
        
        # Create figure
        plt.figure(figsize=figsize)
        
        # Calculate layout
        # Separate samples and documents
        sample_nodes = [n for n, d in self.graph.nodes(data=True) if d.get('node_type') == 'sample']
        doc_nodes = [n for n, d in self.graph.nodes(data=True) if d.get('node_type') == 'document']
        
        # Use spring layout for better spacing
        self.pos = nx.spring_layout(self.graph, k=2, iterations=50, seed=42)
        
        # Draw sample nodes (larger, square)
        sample_colors = plt.cm.Set3(range(len(sample_nodes)))
        sample_color_map = {sample_id: color for sample_id, color in zip(sample_nodes, sample_colors)}
        
        nx.draw_networkx_nodes(
            self.graph,
            self.pos,
            nodelist=sample_nodes,
            node_color=[sample_color_map[n] for n in sample_nodes],
            node_shape='s',
            node_size=3000,
            alpha=0.9,
            edgecolors='black',
            linewidths=2
        )
        
        # Draw document nodes (colored by sample assignment)
        doc_colors = []
        for doc_id in doc_nodes:
            node_data = self.graph.nodes[doc_id]
            sample_id = node_data.get('sample', 'unmatched')
            
            if sample_id == 'unmatched':
                doc_colors.append('lightgray')
            elif sample_id in sample_color_map:
                # Use same color as sample but lighter
                doc_colors.append(sample_color_map[sample_id])
            else:
                doc_colors.append('lightblue')
        
        nx.draw_networkx_nodes(
            self.graph,
            self.pos,
            nodelist=doc_nodes,
            node_color=doc_colors,
            node_shape='o',
            node_size=1500,
            alpha=0.7,
            edgecolors='black',
            linewidths=1.5
        )
        
        # Draw edges
        # Document-to-document edges (solid, gray)
        doc_doc_edges = [(u, v) for u, v, d in self.graph.edges(data=True) 
                         if d.get('edge_type') == 'document-document']
        doc_doc_weights = [self.graph[u][v]['weight'] for u, v in doc_doc_edges]
        
        nx.draw_networkx_edges(
            self.graph,
            self.pos,
            edgelist=doc_doc_edges,
            width=[w * 2 for w in doc_doc_weights],
            alpha=0.4,
            edge_color='gray',
            style='solid'
        )
        
        # Document-to-sample edges (dashed, colored)
        doc_sample_edges = [(u, v) for u, v, d in self.graph.edges(data=True) 
                            if d.get('edge_type') == 'document-sample']
        
        nx.draw_networkx_edges(
            self.graph,
            self.pos,
            edgelist=doc_sample_edges,
            width=2,
            alpha=0.6,
            edge_color='darkblue',
            style='dashed'
        )
        
        # Draw labels
        labels = {}
        for node in self.graph.nodes():
            if node.startswith('sample_'):
                # Show sample number
                labels[node] = f"Sample {node.split('_')[1]}"
            else:
                # Show doc number and match info
                node_data = self.graph.nodes[node]
                match_type = node_data.get('match_type', 'none')
                confidence = node_data.get('confidence', 0.0)
                
                if match_type == 'direct':
                    labels[node] = f"{node.split('_')[1]}\n(D:{confidence:.2f})"
                elif match_type == 'transitive':
                    labels[node] = f"{node.split('_')[1]}\n(T:{confidence:.2f})"
                else:
                    labels[node] = f"{node.split('_')[1]}"
        
        nx.draw_networkx_labels(
            self.graph,
            self.pos,
            labels,
            font_size=8,
            font_weight='bold'
        )
        
        # Add legend
        legend_elements = [
            mpatches.Patch(facecolor='lightgray', edgecolor='black', label='Unmatched Documents'),
            plt.Line2D([0], [0], color='gray', linewidth=2, linestyle='-', label='Doc-Doc Connection'),
            plt.Line2D([0], [0], color='darkblue', linewidth=2, linestyle='--', label='Direct Match'),
            mpatches.Rectangle((0, 0), 1, 1, facecolor='white', edgecolor='black', 
                               linewidth=2, label='Sample (Square)')
        ]
        
        plt.legend(
            handles=legend_elements,
            loc='upper left',
            fontsize=10,
            framealpha=0.9
        )
        
        plt.title(
            'Document Matching Graph\n' +
            '(D:X.XX = Direct match with confidence, T:X.XX = Transitive match)',
            fontsize=14,
            fontweight='bold',
            pad=20
        )
        
        plt.axis('off')
        plt.tight_layout()
        
        # Ensure output directory exists
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        
        # Save figure
        plt.savefig(output_path, dpi=dpi, bbox_inches='tight', facecolor='white')
        plt.close()
        
        print(f"Graph visualization saved to: {output_path}")
    
    def get_graph_stats(self) -> Dict[str, Any]:
        """Get statistics about the graph."""
        if not self.graph:
            self.build_visualization_graph()
        
        return {
            'num_nodes': self.graph.number_of_nodes(),
            'num_edges': self.graph.number_of_edges(),
            'num_samples': len([n for n, d in self.graph.nodes(data=True) 
                               if d.get('node_type') == 'sample']),
            'num_documents': len([n for n, d in self.graph.nodes(data=True) 
                                 if d.get('node_type') == 'document']),
            'num_direct_matches': len([n for n, d in self.graph.nodes(data=True) 
                                      if d.get('match_type') == 'direct']),
            'num_transitive_matches': len([n for n, d in self.graph.nodes(data=True) 
                                          if d.get('match_type') == 'transitive']),
            'num_unmatched': len([n for n, d in self.graph.nodes(data=True) 
                                 if d.get('match_type') == 'none'])
        }
