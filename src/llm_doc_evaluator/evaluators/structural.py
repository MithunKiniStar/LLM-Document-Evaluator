"""Structural evaluator for API documentation completeness."""

from __future__ import annotations

from typing import List, Dict, Any

from ..core.config import EvaluatorConfig
from ..core.models import CodeArtifact, DocumentationArtifact, StructuralEvaluationResult
from .base import BaseEvaluator


class StructuralEvaluator(BaseEvaluator):
    """Evaluates structural completeness of API documentation."""
    
    def evaluate(self, code_artifacts: List[CodeArtifact], 
                 doc_artifacts: List[DocumentationArtifact]) -> StructuralEvaluationResult:
        """Evaluate structural completeness."""
        
        # Simple matching based on names
        matched_pairs = []
        unmatched_code = code_artifacts.copy()
        
        for doc_artifact in doc_artifacts:
            best_match = None
            best_similarity = 0.0
            
            for code_artifact in unmatched_code:
                similarity = self._calculate_similarity(doc_artifact.name, code_artifact.name)
                if similarity > best_similarity:
                    best_match = code_artifact
                    best_similarity = similarity
            
            if best_match and best_similarity >= 0.8:
                matched_pairs.append((best_match, doc_artifact))
                unmatched_code.remove(best_match)
        
        # Calculate scores
        total_code_artifacts = len(code_artifacts)
        documented_artifacts = len(matched_pairs)
        
        coverage_score = documented_artifacts / total_code_artifacts if total_code_artifacts > 0 else 0.0
        completeness_score = coverage_score  # Simplified
        overall_score = (coverage_score + completeness_score) / 2
        
        critical_issues = len(unmatched_code)
        
        return StructuralEvaluationResult(
            overall_score=overall_score,
            coverage_score=coverage_score,
            completeness_score=completeness_score,
            critical_issues=critical_issues,
            summary={
                'total_code_artifacts': total_code_artifacts,
                'documented_artifacts': documented_artifacts,
                'undocumented_artifacts': len(unmatched_code)
            },
            recommendations=[
                f"Document {len(unmatched_code)} missing code artifacts"
            ] if unmatched_code else ["Documentation coverage is complete"]
        )
    
    def _calculate_similarity(self, name1: str, name2: str) -> float:
        """Calculate similarity between two names."""
        if name1.lower() == name2.lower():
            return 1.0
        elif name1.lower() in name2.lower() or name2.lower() in name1.lower():
            return 0.8
        else:
            return 0.0
