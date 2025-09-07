"""Base evaluator class with common functionality."""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from typing import List, Set, Dict, Any

from ..core.config import EvaluatorConfig
from ..core.models import CodeArtifact, TutorialDocument


class BaseEvaluator(ABC):
    """Base class for all evaluators."""
    
    def __init__(self, config: EvaluatorConfig):
        """Initialize base evaluator."""
        self.config = config
        self.logger = logging.getLogger(self.__class__.__name__)
    
    @abstractmethod
    def evaluate(self, *args, **kwargs):
        """Perform evaluation - must be implemented by subclasses."""
        pass
    
    def _extract_services_from_code(self, code_artifacts: List[CodeArtifact]) -> Set[str]:
        """Extract service names from code artifacts."""
        services = set()
        
        for artifact in code_artifacts:
            file_path = artifact.file_path.lower()
            
            # Extract service names from file paths
            if 'service' in file_path:
                # Look for patterns like "user-service", "product-service"
                import re
                service_matches = re.findall(r'([a-z]+)-service', file_path)
                services.update(service_matches)
                
                # Also look for service directories
                path_parts = file_path.split('/')
                for part in path_parts:
                    if part.endswith('-service'):
                        service_name = part.replace('-service', '')
                        services.add(service_name)
            
            # Look for gateway and config server
            if 'gateway' in file_path:
                services.add('api-gateway')
            if 'config' in file_path and 'server' in file_path:
                services.add('config-server')
        
        return services
    
    def _calculate_completeness_score(self, documents: List[TutorialDocument]) -> float:
        """Calculate completeness score based on content depth and breadth."""
        if not documents:
            return 0.0
        
        score_factors = []
        
        # Check if documents meet minimum word count
        adequate_length_docs = sum(
            1 for doc in documents 
            if doc.total_word_count >= self.config.evaluation.min_words_per_document
        )
        length_score = adequate_length_docs / len(documents)
        score_factors.append(length_score * 0.3)
        
        # Check if documents have sufficient sections
        adequate_sections_docs = sum(
            1 for doc in documents 
            if len(doc.sections) >= self.config.evaluation.min_sections_per_document
        )
        sections_score = adequate_sections_docs / len(documents)
        score_factors.append(sections_score * 0.3)
        
        # Check for code examples
        docs_with_code = sum(1 for doc in documents if doc.code_snippet_count > 0)
        code_score = docs_with_code / len(documents)
        score_factors.append(code_score * 0.2)
        
        # Check for concept coverage
        total_concepts = sum(len(doc.concepts_covered) for doc in documents)
        avg_concepts_per_doc = total_concepts / len(documents)
        concept_score = min(1.0, avg_concepts_per_doc / 10)  # Normalize to 10 concepts per doc
        score_factors.append(concept_score * 0.2)
        
        return max(0.0, min(1.0, sum(score_factors)))
    
    def _calculate_structure_score(self, documents: List[TutorialDocument]) -> float:
        """Calculate structure score based on document organization."""
        if not documents:
            return 0.0
        
        score_factors = []
        
        # Check for proper heading hierarchy
        proper_hierarchy_docs = sum(1 for doc in documents if self._has_proper_heading_hierarchy(doc))
        hierarchy_score = proper_hierarchy_docs / len(documents)
        score_factors.append(hierarchy_score * 0.4)
        
        # Check for balanced section lengths
        balanced_docs = sum(1 for doc in documents if self._has_balanced_sections(doc))
        balance_score = balanced_docs / len(documents)
        score_factors.append(balance_score * 0.3)
        
        # Check for logical progression (chapters/ordering)
        ordered_docs = sum(1 for doc in documents if doc.chapter_number is not None)
        order_score = ordered_docs / len(documents)
        score_factors.append(order_score * 0.3)
        
        return max(0.0, min(1.0, sum(score_factors)))
    
    def _calculate_coverage_score(self, documents: List[TutorialDocument], 
                                 services_in_code: Set[str]) -> float:
        """Calculate coverage score based on how well docs cover the codebase."""
        if not documents or not services_in_code:
            return 0.5  # Neutral score if no comparison possible
        
        # Service coverage
        services_documented = set()
        for doc in documents:
            services_documented.update(doc.services_covered)
        
        service_coverage = len(services_documented & services_in_code) / len(services_in_code)
        
        # Technology coverage (basic check for common technologies)
        expected_technologies = {'spring boot', 'jwt', 'rest', 'api', 'microservices'}
        technologies_documented = set()
        for doc in documents:
            technologies_documented.update([tech.lower() for tech in doc.technologies_covered])
        
        tech_coverage = len(technologies_documented & expected_technologies) / len(expected_technologies)
        
        # Combine scores
        coverage_score = (service_coverage * 0.7 + tech_coverage * 0.3)
        return max(0.0, min(1.0, coverage_score))
    
    def _calculate_clarity_score(self, documents: List[TutorialDocument]) -> float:
        """Calculate clarity score based on readability and explanation quality."""
        if not documents:
            return 0.0
        
        score_factors = []
        
        # Check for explanatory content (not just code dumps)
        docs_with_explanations = 0
        for doc in documents:
            explanation_ratio = self._calculate_explanation_ratio(doc)
            if explanation_ratio >= 0.7:  # At least 70% explanatory text
                docs_with_explanations += 1
        
        explanation_score = docs_with_explanations / len(documents)
        score_factors.append(explanation_score * 0.4)
        
        # Check for examples and illustrations
        docs_with_examples = sum(1 for doc in documents if doc.code_snippet_count > 0)
        example_score = docs_with_examples / len(documents)
        score_factors.append(example_score * 0.3)
        
        # Check for proper introduction and conclusion sections
        docs_with_intro = sum(1 for doc in documents if self._has_introduction(doc))
        intro_score = docs_with_intro / len(documents)
        score_factors.append(intro_score * 0.3)
        
        return max(0.0, min(1.0, sum(score_factors)))
    
    def _has_proper_heading_hierarchy(self, document: TutorialDocument) -> bool:
        """Check if document has proper heading hierarchy."""
        if not document.sections:
            return False
        
        # Check that we don't jump more than one level at a time
        prev_level = 0
        for section in document.sections:
            if section.level - prev_level > 2:  # Allow some flexibility
                return False
            prev_level = section.level
        
        return True
    
    def _has_balanced_sections(self, document: TutorialDocument) -> bool:
        """Check if document sections are reasonably balanced in length."""
        if len(document.sections) < 2:
            return True
        
        section_lengths = [len(section.content.split()) for section in document.sections]
        avg_length = sum(section_lengths) / len(section_lengths)
        
        # Check if any section is extremely short or long compared to average
        for length in section_lengths:
            if length < avg_length * 0.3 or length > avg_length * 3:
                return False
        
        return True
    
    def _calculate_explanation_ratio(self, document: TutorialDocument) -> float:
        """Calculate ratio of explanatory text vs code blocks."""
        if not document.sections:
            return 0.0
        
        total_chars = sum(len(section.content) for section in document.sections)
        code_chars = sum(
            sum(len(snippet) for snippet in section.code_snippets)
            for section in document.sections
        )
        
        if total_chars == 0:
            return 0.0
        
        return (total_chars - code_chars) / total_chars
    
    def _has_introduction(self, document: TutorialDocument) -> bool:
        """Check if document has a proper introduction."""
        if not document.sections:
            return False
        
        first_section = document.sections[0]
        intro_keywords = ['introduction', 'overview', 'welcome', 'what is', 'getting started']
        
        return any(keyword in first_section.title.lower() for keyword in intro_keywords)
    
    def _gather_statistics(self, documents: List[TutorialDocument], 
                          services_in_code: Set[str]) -> Dict[str, Any]:
        """Gather comprehensive statistics about the documentation."""
        if not documents:
            return {}
        
        services_documented = set()
        concepts_covered = set()
        technologies_covered = set()
        
        for doc in documents:
            services_documented.update(doc.services_covered)
            concepts_covered.update(doc.concepts_covered)
            technologies_covered.update(doc.technologies_covered)
        
        return {
            'total_documents': len(documents),
            'total_sections': sum(len(doc.sections) for doc in documents),
            'total_word_count': sum(doc.total_word_count for doc in documents),
            'average_words_per_document': sum(doc.total_word_count for doc in documents) // len(documents),
            'services_documented': services_documented,
            'services_in_code': services_in_code,
            'service_coverage_percentage': (
                len(services_documented & services_in_code) / len(services_in_code) * 100
                if services_in_code else 0.0
            ),
            'concepts_covered': concepts_covered,
            'technologies_covered': technologies_covered,
            'documents_with_proper_structure': sum(
                1 for doc in documents 
                if self._has_proper_heading_hierarchy(doc) and self._has_balanced_sections(doc)
            ),
            'sections_with_code_examples': sum(
                len([s for s in doc.sections if s.code_snippets])
                for doc in documents
            ),
        }
    
    def _identify_issues(self, documents: List[TutorialDocument], 
                        services_in_code: Set[str], 
                        semantic_evaluations: List = None) -> List[str]:
        """Identify issues with the documentation."""
        issues = []
        
        # Check for missing documents
        if len(documents) < 3:
            issues.append(f"Only {len(documents)} tutorial documents found - consider adding more comprehensive coverage")
        
        # Check for short documents
        short_docs = [
            doc for doc in documents 
            if doc.total_word_count < self.config.evaluation.min_words_per_document
        ]
        if short_docs:
            issues.append(f"{len(short_docs)} documents are shorter than recommended ({self.config.evaluation.min_words_per_document} words)")
        
        # Check for missing code examples
        docs_without_code = [doc for doc in documents if doc.code_snippet_count == 0]
        if docs_without_code:
            issues.append(f"{len(docs_without_code)} documents lack code examples")
        
        # Check service coverage
        services_documented = set()
        for doc in documents:
            services_documented.update(doc.services_covered)
        
        missing_services = services_in_code - services_documented
        if missing_services:
            issues.append(f"Services not covered in documentation: {', '.join(missing_services)}")
        
        # Add semantic issues if available
        if semantic_evaluations:
            hallucinated_count = sum(
                1 for eval in semantic_evaluations 
                if eval.faithfulness_label == 'hallucinated'
            )
            if hallucinated_count > 0:
                issues.append(f"{hallucinated_count} documents contain hallucinated or inaccurate content")
            
            low_accuracy_count = sum(
                1 for eval in semantic_evaluations 
                if eval.accuracy_score < 0.6
            )
            if low_accuracy_count > 0:
                issues.append(f"{low_accuracy_count} documents have low technical accuracy")
        
        return issues
    
    def _generate_recommendations(self, documents: List[TutorialDocument], 
                                 services_in_code: Set[str],
                                 semantic_evaluations: List = None) -> List[str]:
        """Generate actionable recommendations."""
        recommendations = []
        
        # Content recommendations
        avg_words = sum(doc.total_word_count for doc in documents) / len(documents) if documents else 0
        if avg_words < self.config.evaluation.min_words_per_document:
            recommendations.append(
                f"Expand document content - average {avg_words:.0f} words, "
                f"recommended {self.config.evaluation.min_words_per_document}+"
            )
        
        # Structure recommendations
        docs_without_proper_structure = [
            doc for doc in documents 
            if not (self._has_proper_heading_hierarchy(doc) and self._has_balanced_sections(doc))
        ]
        if docs_without_proper_structure:
            recommendations.append("Improve document structure with clear headings and logical flow")
        
        # Code example recommendations
        total_sections = sum(len(doc.sections) for doc in documents)
        sections_with_code = sum(
            len([s for s in doc.sections if s.code_snippets])
            for doc in documents
        )
        code_ratio = sections_with_code / total_sections if total_sections > 0 else 0
        
        if code_ratio < self.config.evaluation.min_code_examples_ratio:
            recommendations.append(
                f"Add more code examples - only {code_ratio:.1%} of sections have code snippets"
            )
        
        # Coverage recommendations
        services_documented = set()
        for doc in documents:
            services_documented.update(doc.services_covered)
        
        missing_services = services_in_code - services_documented
        if missing_services:
            recommendations.append(f"Add documentation for services: {', '.join(missing_services)}")
        
        # Semantic recommendations
        if semantic_evaluations:
            low_faithfulness = [
                eval for eval in semantic_evaluations 
                if eval.faithfulness_score < 0.7
            ]
            if low_faithfulness:
                recommendations.append(
                    f"Review {len(low_faithfulness)} documents for accuracy against actual implementation"
                )
            
            # Add specific suggestions from LLM evaluations
            all_suggestions = []
            for eval in semantic_evaluations:
                all_suggestions.extend(eval.suggestions)
            
            # Get most common suggestions
            from collections import Counter
            suggestion_counts = Counter(all_suggestions)
            for suggestion, count in suggestion_counts.most_common(3):
                if count > 1:
                    recommendations.append(f"{suggestion} (mentioned {count} times)")
        
        # General recommendations
        if len(documents) < 5:
            recommendations.append("Consider adding more tutorial chapters to cover advanced topics")
        
        if not recommendations:
            recommendations.append("Documentation structure looks good! Consider adding more examples and edge cases.")
        
        return recommendations
