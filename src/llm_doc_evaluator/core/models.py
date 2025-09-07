"""Core data models for the documentation evaluator."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Union

from pydantic import BaseModel, Field, validator


class DocumentationType(str, Enum):
    """Types of documentation that can be evaluated."""
    
    API = "api"
    TUTORIAL = "tutorial"


class Language(str, Enum):
    """Supported programming languages."""
    
    PYTHON = "python"
    JAVA = "java"
    AUTO = "auto"


class ReportFormat(str, Enum):
    """Supported report output formats."""
    
    MARKDOWN = "markdown"
    HTML = "html"
    JSON = "json"


@dataclass
class CodeArtifact:
    """Represents a code artifact extracted from source code via AST analysis."""
    
    name: str
    type: str  # 'module', 'package', 'class', 'interface', 'function', 'method'
    file_path: str
    line_number: int
    parameters: List[Dict[str, Any]] = field(default_factory=list)
    return_type: Optional[str] = None
    exceptions: List[str] = field(default_factory=list)  # thrown/raised exceptions
    docstring: Optional[str] = None
    parent_class: Optional[str] = None
    parent_module: Optional[str] = None
    visibility: str = "public"
    is_static: bool = False
    is_abstract: bool = False
    complexity_score: Optional[float] = None  # For prioritizing documentation needs
    
    # Additional metadata for comprehensive AST analysis
    imports: List[str] = field(default_factory=list)  # For modules
    interfaces_implemented: List[str] = field(default_factory=list)  # For classes
    inheritance_hierarchy: List[str] = field(default_factory=list)  # For classes


@dataclass
class DocumentationArtifact:
    """Represents a documentation artifact mapped to code entities."""
    
    name: str
    type: str
    file_path: str
    content: str
    section: Optional[str] = None
    parent_class: Optional[str] = None
    
    # Required documentation sections per architecture spec (3.3)
    summary: Optional[str] = None
    parameters: List[Dict[str, Any]] = field(default_factory=list)  # documented parameters
    return_info: Optional[str] = None
    exceptions_documented: List[str] = field(default_factory=list)  # documented exceptions
    examples: List[str] = field(default_factory=list)  # usage examples
    
    # Completeness tracking
    has_summary: bool = False
    has_parameter_descriptions: bool = False
    has_return_description: bool = False
    has_exception_descriptions: bool = False
    has_usage_examples: bool = False
    
    # Tutorial-specific fields
    tutorial_narrative_context: Optional[str] = None
    instructional_quality_notes: List[str] = field(default_factory=list)
    
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def calculate_completeness_score(self) -> float:
        """Calculate 0-100% completeness score per architecture spec."""
        required_sections = [
            self.has_summary,
            self.has_parameter_descriptions,
            self.has_return_description, 
            self.has_exception_descriptions,
            self.has_usage_examples
        ]
        return sum(required_sections) / len(required_sections)


@dataclass
class TutorialSection:
    """Represents a section in tutorial documentation."""
    
    title: str
    level: int
    content: str
    file_path: str
    line_number: int
    subsections: List[TutorialSection] = field(default_factory=list)
    code_snippets: List[str] = field(default_factory=list)
    concepts_mentioned: List[str] = field(default_factory=list)
    services_mentioned: List[str] = field(default_factory=list)
    technologies_mentioned: List[str] = field(default_factory=list)


@dataclass
class TutorialDocument:
    """Represents a complete tutorial document."""
    
    title: str
    file_path: str
    sections: List[TutorialSection]
    chapter_number: Optional[int] = None
    total_word_count: int = 0
    code_snippet_count: int = 0
    concepts_covered: Set[str] = field(default_factory=set)
    services_covered: Set[str] = field(default_factory=set)
    technologies_covered: Set[str] = field(default_factory=set)


class SemanticEvaluation(BaseModel):
    """Results of LLM-as-a-judge semantic evaluation for a single artifact."""
    
    code_artifact: CodeArtifact
    doc_artifact: Union[DocumentationArtifact, TutorialDocument]
    
    # Core semantic metrics per architecture spec (3.4)
    faithfulness_score: float = Field(ge=0.0, le=1.0, description="Consistency with actual code behavior")
    faithfulness_label: str = Field(pattern="^(Faithful|Incomplete|Hallucinated)$", description="Categorical faithfulness assessment")
    
    # Hallucination detection (critical for LLM-generated docs)
    hallucination_detected: bool = Field(default=False, description="Whether fabricated information was found")
    hallucination_details: List[str] = Field(default_factory=list, description="Specific hallucination examples")
    
    # Additional quality metrics
    accuracy_score: float = Field(ge=0.0, le=1.0, description="Technical correctness")
    helpfulness_score: float = Field(ge=1.0, le=10.0, description="Instructional quality rating for tutorials")
    clarity_score: float = Field(ge=0.0, le=1.0, description="Explanation clarity")
    
    # Detailed feedback
    issues: List[str] = Field(default_factory=list, description="Identified problems")
    strengths: List[str] = Field(default_factory=list, description="Quality aspects")
    suggestions: List[str] = Field(default_factory=list, description="Improvement recommendations")
    confidence: float = Field(ge=0.0, le=1.0, description="LLM evaluation confidence")
    
    # Missing elements detection
    missing_parameters: List[str] = Field(default_factory=list, description="Parameters not documented")
    missing_exceptions: List[str] = Field(default_factory=list, description="Exceptions not documented")
    missing_examples: bool = Field(default=False, description="Whether usage examples are missing")
    
    class Config:
        arbitrary_types_allowed = True


class StructuralEvaluationResult(BaseModel):
    """Results of AST-based structural completeness evaluation per architecture spec (3.3)."""
    
    # Core metrics from architecture specification (Section 4)
    completeness_score: float = Field(ge=0.0, le=1.0, description="Percentage coverage of expected doc sections")
    overall_score: float = Field(ge=0.0, le=1.0, description="Overall structural quality")
    coverage_score: float = Field(ge=0.0, le=1.0, description="Code artifact coverage percentage")
    
    # Detailed completeness tracking
    total_code_artifacts: int = Field(ge=0, description="Total extractable code entities")
    documented_artifacts: int = Field(ge=0, description="Code entities with documentation")
    undocumented_artifacts: int = Field(ge=0, description="Missing documentation count")
    
    # Per-entity completeness scores (0-100% per architecture spec)
    entity_completeness_scores: List[Dict[str, Any]] = Field(default_factory=list, description="Per-entity 0-100% scores")
    
    # Missing sections analysis
    missing_summaries: int = Field(ge=0, description="Entities without summary documentation")
    missing_parameter_docs: int = Field(ge=0, description="Entities without parameter descriptions")
    missing_return_docs: int = Field(ge=0, description="Entities without return value documentation")
    missing_exception_docs: int = Field(ge=0, description="Entities without exception documentation")
    missing_examples: int = Field(ge=0, description="Entities without usage examples")
    
    # Critical issues flagging
    critical_issues: int = Field(ge=0, description="Count of critical documentation gaps")
    flagged_entities: List[str] = Field(default_factory=list, description="Entities failing quality thresholds")
    
    summary: Dict[str, Any] = Field(default_factory=dict)
    recommendations: List[str] = Field(default_factory=list)


class SemanticEvaluationResult(BaseModel):
    """Results of LLM-as-a-judge semantic evaluation per architecture spec (3.4)."""
    
    # Core metrics from architecture specification (Section 4)
    overall_score: float = Field(ge=0.0, le=1.0, description="Overall semantic quality")
    faithfulness_score: float = Field(ge=0.0, le=1.0, description="Average faithfulness across all entities")
    accuracy_score: float = Field(ge=0.0, le=1.0, description="Average technical accuracy")
    clarity_score: float = Field(ge=0.0, le=1.0, description="Average explanation clarity")
    helpfulness_score: float = Field(ge=1.0, le=10.0, description="LLM-assigned instructional quality rating")
    
    # Hallucination detection metrics (critical for architecture spec)
    hallucination_count: int = Field(ge=0, description="Number of docs flagged as factually inconsistent")
    hallucinated_entities: List[str] = Field(default_factory=list, description="Specific entities with hallucinations")
    hallucination_details: List[str] = Field(default_factory=list, description="Detailed hallucination descriptions")
    
    # Faithfulness categorization
    faithful_count: int = Field(ge=0, description="Count of 'Faithful' evaluations")
    incomplete_count: int = Field(ge=0, description="Count of 'Incomplete' evaluations") 
    hallucinated_count_categorized: int = Field(ge=0, description="Count of 'Hallucinated' evaluations")
    
    # Missing documentation elements
    missing_parameter_descriptions: int = Field(ge=0, description="Entities with undocumented parameters")
    missing_return_descriptions: int = Field(ge=0, description="Entities with undocumented return values")
    missing_exception_descriptions: int = Field(ge=0, description="Entities with undocumented exceptions")
    missing_usage_examples: int = Field(ge=0, description="Entities without usage examples")
    
    # Individual evaluations
    evaluations: List[SemanticEvaluation] = Field(default_factory=list, description="Per-entity evaluation results")
    
    # CI/CD integration fields
    quality_threshold_failures: int = Field(ge=0, description="Entities failing minimum quality thresholds")
    ci_pipeline_status: str = Field(default="PASS", description="PASS/FAIL status for CI/CD gating")
    
    summary: Dict[str, Any] = Field(default_factory=dict)
    recommendations: List[str] = Field(default_factory=list)


class TutorialEvaluationResult(BaseModel):
    """Results of tutorial documentation evaluation."""
    
    overall_score: float = Field(ge=0.0, le=1.0)
    completeness_score: float = Field(ge=0.0, le=1.0)
    structure_score: float = Field(ge=0.0, le=1.0)
    coverage_score: float = Field(ge=0.0, le=1.0)
    clarity_score: float = Field(ge=0.0, le=1.0)
    semantic_score: float = Field(ge=0.0, le=1.0, description="LLM-as-a-judge semantic evaluation")
    
    # Content metrics
    total_documents: int = Field(ge=0)
    total_sections: int = Field(ge=0)
    total_word_count: int = Field(ge=0)
    average_words_per_document: int = Field(ge=0)
    
    # Coverage analysis
    services_documented: Set[str] = Field(default_factory=set)
    services_in_code: Set[str] = Field(default_factory=set)
    service_coverage_percentage: float = Field(ge=0.0, le=100.0)
    
    concepts_covered: Set[str] = Field(default_factory=set)
    technologies_covered: Set[str] = Field(default_factory=set)
    
    # Structure analysis
    documents_with_proper_structure: int = Field(ge=0)
    sections_with_code_examples: int = Field(ge=0)
    
    # LLM evaluation results
    semantic_evaluations: List[SemanticEvaluation] = Field(default_factory=list)
    
    # Issues and recommendations
    issues: List[str] = Field(default_factory=list)
    recommendations: List[str] = Field(default_factory=list)
    summary: Dict[str, Any] = Field(default_factory=dict)


class EvaluationResult(BaseModel):
    """Complete evaluation result containing all evaluation types."""
    
    doc_type: DocumentationType
    language: Language
    code_dir: str
    doc_dir: str
    
    # Evaluation results
    structural_result: Optional[StructuralEvaluationResult] = None
    semantic_result: Optional[SemanticEvaluationResult] = None
    tutorial_result: Optional[TutorialEvaluationResult] = None
    
    # Metadata
    total_code_artifacts: int = Field(ge=0)
    total_doc_artifacts: int = Field(ge=0)
    evaluation_timestamp: str
    
    @validator('structural_result', 'semantic_result', 'tutorial_result')
    def validate_results_based_on_doc_type(cls, v, values):
        """Ensure appropriate results are present based on documentation type."""
        doc_type = values.get('doc_type')
        
        if doc_type == DocumentationType.API:
            # API documentation should have structural and semantic results
            pass
        elif doc_type == DocumentationType.TUTORIAL:
            # Tutorial documentation should have tutorial result
            pass
        
        return v
    
    def get_overall_score(self) -> float:
        """Get the overall evaluation score."""
        if self.doc_type == DocumentationType.TUTORIAL and self.tutorial_result:
            return self.tutorial_result.overall_score
        elif self.doc_type == DocumentationType.API:
            structural_score = self.structural_result.overall_score if self.structural_result else 0.0
            semantic_score = self.semantic_result.overall_score if self.semantic_result else 0.0
            return (structural_score + semantic_score) / 2
        return 0.0
    
    def get_recommendations(self) -> List[str]:
        """Get all recommendations from all evaluation types."""
        recommendations = []
        
        if self.structural_result:
            recommendations.extend(self.structural_result.recommendations)
        if self.semantic_result:
            recommendations.extend(self.semantic_result.recommendations)
        if self.tutorial_result:
            recommendations.extend(self.tutorial_result.recommendations)
        
        return recommendations
