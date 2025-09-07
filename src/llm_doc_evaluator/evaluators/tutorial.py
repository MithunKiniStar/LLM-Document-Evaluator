"""Tutorial documentation evaluator with LLM-as-a-judge semantic evaluation."""

from __future__ import annotations

import logging
from typing import List, Set
from concurrent.futures import ThreadPoolExecutor, as_completed
import time

from ..core.config import EvaluatorConfig
from ..core.models import (
    CodeArtifact,
    TutorialDocument,
    TutorialEvaluationResult,
    SemanticEvaluation,
)
from .base import BaseEvaluator
from .semantic import LLMEvaluator


class TutorialEvaluator(BaseEvaluator):
    """Evaluator for tutorial-style documentation with LLM-as-a-judge semantic evaluation."""
    
    def __init__(self, config: EvaluatorConfig):
        """Initialize tutorial evaluator with mandatory LLM evaluation."""
        super().__init__(config)
        
        # LLM evaluation is MANDATORY - no optional logic
        if not config.llm:
            raise ValueError(
                "LLM configuration is required for tutorial evaluation. "
                "Please provide a configuration file with your Azure OpenAI or OpenAI credentials."
            )
        
        self.llm_evaluator = LLMEvaluator(config.llm)
        
        # Quality thresholds from config
        self.min_words_per_document = config.evaluation.min_words_per_document
        self.min_sections_per_document = config.evaluation.min_sections_per_document
        self.min_code_examples_ratio = config.evaluation.min_code_examples_ratio
        
        # Evaluation weights
        self.completeness_weight = config.evaluation.completeness_weight
        self.structure_weight = config.evaluation.structure_weight
        self.coverage_weight = config.evaluation.coverage_weight
        self.semantic_weight = config.evaluation.semantic_weight
    
    def evaluate(
        self,
        code_artifacts: List[CodeArtifact],
        tutorial_documents: List[TutorialDocument]
    ) -> TutorialEvaluationResult:
        """Evaluate tutorial documentation with hybrid approach."""
        self.logger.info("Starting tutorial documentation evaluation")
        
        if not tutorial_documents:
            return self._create_empty_result()
        
        # Extract services from code
        services_in_code = self._extract_services_from_code(code_artifacts)
        
        # 1. Deterministic/Rule-based evaluation
        completeness_score = self._calculate_completeness_score(tutorial_documents)
        structure_score = self._calculate_structure_score(tutorial_documents)
        coverage_score = self._calculate_coverage_score(tutorial_documents, services_in_code)
        clarity_score = self._calculate_clarity_score(tutorial_documents)
        
        # 2. LLM-as-a-judge semantic evaluation (MANDATORY)
        self.logger.info("Performing mandatory LLM-as-a-judge semantic evaluation...")
        semantic_evaluations = self._evaluate_semantic_quality(
            code_artifacts, tutorial_documents
        )
        semantic_score = self._calculate_semantic_score(semantic_evaluations)
        
        # 3. Calculate overall score using hybrid approach
        overall_score = (
            completeness_score * self.completeness_weight +
            structure_score * self.structure_weight +
            coverage_score * self.coverage_weight +
            semantic_score * self.semantic_weight
        )
        
        # Gather statistics and analysis
        statistics = self._gather_statistics(tutorial_documents, services_in_code)
        issues = self._identify_issues(tutorial_documents, services_in_code, semantic_evaluations)
        recommendations = self._generate_recommendations(
            tutorial_documents, services_in_code, semantic_evaluations
        )
        
        result = TutorialEvaluationResult(
            overall_score=overall_score,
            completeness_score=completeness_score,
            structure_score=structure_score,
            coverage_score=coverage_score,
            clarity_score=clarity_score,
            semantic_score=semantic_score,
            semantic_evaluations=semantic_evaluations,
            issues=issues,
            recommendations=recommendations,
            summary=statistics,
            **statistics  # Unpack statistics into result
        )
        
        self.logger.info(f"Tutorial evaluation completed. Overall score: {overall_score:.2f}")
        return result
    
    def _evaluate_semantic_quality(
        self,
        code_artifacts: List[CodeArtifact],
        tutorial_documents: List[TutorialDocument]
    ) -> List[SemanticEvaluation]:
        """Evaluate semantic quality using LLM-as-a-judge."""
        if not self.llm_evaluator:
            return []
        
        evaluations = []
        
        # Create evaluation tasks for each tutorial document
        evaluation_tasks = []
        for doc in tutorial_documents:
            # Find related code artifacts based on services mentioned
            related_artifacts = self._find_related_code_artifacts(doc, code_artifacts)
            if related_artifacts:
                evaluation_tasks.append((doc, related_artifacts))
        
        # Evaluate in parallel with rate limiting
        if self.config.llm.max_workers == 1:
            # Sequential evaluation
            for doc, related_artifacts in evaluation_tasks:
                evaluation = self._evaluate_single_tutorial(doc, related_artifacts)
                if evaluation:
                    evaluations.append(evaluation)
                time.sleep(self.config.llm.rate_limit_delay)
        else:
            # Parallel evaluation
            with ThreadPoolExecutor(max_workers=self.config.llm.max_workers) as executor:
                future_to_task = {
                    executor.submit(self._evaluate_single_tutorial, doc, artifacts): (doc, artifacts)
                    for doc, artifacts in evaluation_tasks
                }
                
                for future in as_completed(future_to_task):
                    evaluation = future.result()
                    if evaluation:
                        evaluations.append(evaluation)
                    time.sleep(self.config.llm.rate_limit_delay)
        
        return evaluations
    
    def _evaluate_single_tutorial(
        self,
        tutorial_doc: TutorialDocument,
        related_artifacts: List[CodeArtifact]
    ) -> SemanticEvaluation | None:
        """Evaluate a single tutorial document using LLM-as-a-judge."""
        
        try:
            # Create evaluation prompt for tutorial
            prompt = self._create_tutorial_evaluation_prompt(tutorial_doc, related_artifacts)
            
            # Get LLM evaluation
            llm_result = self.llm_evaluator.evaluate_content(prompt)
            
            # Convert to SemanticEvaluation (using first related artifact as representative)
            representative_artifact = related_artifacts[0] if related_artifacts else None
            
            return SemanticEvaluation(
                code_artifact=representative_artifact,
                doc_artifact=tutorial_doc,
                faithfulness_score=llm_result.get('faithfulness_score', 0.5),
                faithfulness_label=llm_result.get('faithfulness_label', 'incomplete'),
                accuracy_score=llm_result.get('accuracy_score', 0.5),
                clarity_score=llm_result.get('clarity_score', 0.5),
                issues=llm_result.get('issues', []),
                strengths=llm_result.get('strengths', []),
                suggestions=llm_result.get('suggestions', []),
                confidence=llm_result.get('confidence', 0.5)
            )
            
        except Exception as e:
            self.logger.error(f"Error evaluating tutorial {tutorial_doc.title}: {e}")
            return None
    
    def _create_tutorial_evaluation_prompt(
        self,
        tutorial_doc: TutorialDocument,
        related_artifacts: List[CodeArtifact]
    ) -> str:
        """Create LLM evaluation prompt for tutorial documentation."""
        # Summarize related code artifacts
        code_summary = self._summarize_code_artifacts(related_artifacts)
        
        prompt = f"""
You are an expert technical documentation reviewer. Evaluate this tutorial documentation against the actual codebase implementation.

**Tutorial Document:**
- Title: {tutorial_doc.title}
- Word Count: {tutorial_doc.total_word_count}
- Sections: {len(tutorial_doc.sections)}
- Services Covered: {', '.join(tutorial_doc.services_covered)}
- Technologies Mentioned: {', '.join(tutorial_doc.technologies_covered)}

**Tutorial Content Summary:**
{self._summarize_tutorial_content(tutorial_doc)}

**Related Code Implementation:**
{code_summary}

**Evaluation Criteria:**

1. **Faithfulness (0-1)**: Does the tutorial accurately describe the actual system architecture and implementation?
   - 1.0: Perfect accuracy, no contradictions with code
   - 0.5-0.9: Mostly accurate with minor discrepancies  
   - 0.0-0.4: Contains significant inaccuracies or hallucinations

2. **Technical Accuracy (0-1)**: Are the technical details, configurations, and workflows correct?
   - Check if described services, APIs, and integrations match the code
   - Verify if architectural patterns and designs are accurately represented

3. **Clarity (0-1)**: Is the tutorial clear, well-structured, and educational?
   - Logical flow and progression
   - Appropriate level of detail for the target audience
   - Clear explanations of concepts

**Focus Areas:**
- Does the tutorial describe services/components that actually exist in the code?
- Are the described interactions and workflows accurate?
- Are configuration examples and code snippets correct?
- Does the tutorial explain the actual architecture vs. invented features?

Respond in JSON format:
{{
  "faithfulness_score": float,
  "faithfulness_label": "faithful|incomplete|hallucinated",
  "accuracy_score": float,
  "clarity_score": float,
  "issues": [list of specific problems found],
  "strengths": [list of good aspects],
  "suggestions": [list of improvement recommendations],
  "confidence": float
}}

Be strict about hallucinations - flag any content that describes non-existent features, incorrect architectures, or invented implementations.
"""
        return prompt
    
    def _find_related_code_artifacts(
        self,
        tutorial_doc: TutorialDocument,
        code_artifacts: List[CodeArtifact]
    ) -> List[CodeArtifact]:
        """Find code artifacts related to a tutorial document."""
        related_artifacts = []
        
        # Find artifacts from services mentioned in the tutorial
        for service in tutorial_doc.services_covered:
            service_artifacts = [
                artifact for artifact in code_artifacts
                if service.lower() in artifact.file_path.lower()
            ]
            related_artifacts.extend(service_artifacts)
        
        # If no service-specific artifacts found, use a representative sample
        if not related_artifacts:
            # Take a sample of artifacts from different services
            services_found = set()
            for artifact in code_artifacts:
                service_name = self._extract_service_from_path(artifact.file_path)
                if service_name and service_name not in services_found:
                    related_artifacts.append(artifact)
                    services_found.add(service_name)
                    if len(related_artifacts) >= 5:  # Limit sample size
                        break
        
        return related_artifacts[:10]  # Limit to avoid token limits
    
    def _summarize_code_artifacts(self, artifacts: List[CodeArtifact]) -> str:
        """Create a summary of code artifacts for LLM evaluation."""
        if not artifacts:
            return "No related code artifacts found."
        
        summary_lines = []
        
        # Group by service/module
        services = {}
        for artifact in artifacts:
            service = self._extract_service_from_path(artifact.file_path)
            if service not in services:
                services[service] = []
            services[service].append(artifact)
        
        for service, service_artifacts in services.items():
            summary_lines.append(f"\n**{service.title()} Service:**")
            for artifact in service_artifacts[:3]:  # Limit per service
                summary_lines.append(f"- {artifact.type}: {artifact.name}")
                if artifact.docstring:
                    summary_lines.append(f"  Description: {artifact.docstring[:100]}...")
        
        return "\n".join(summary_lines)
    
    def _summarize_tutorial_content(self, tutorial_doc: TutorialDocument) -> str:
        """Create a summary of tutorial content."""
        summary_lines = [f"**{tutorial_doc.title}**\n"]
        
        for section in tutorial_doc.sections[:5]:  # First 5 sections
            summary_lines.append(f"- {section.title}")
            if section.content:
                # Get first few sentences
                content_preview = section.content[:200] + "..." if len(section.content) > 200 else section.content
                summary_lines.append(f"  {content_preview}")
        
        return "\n".join(summary_lines)
    
    def _calculate_semantic_score(self, evaluations: List[SemanticEvaluation]) -> float:
        """Calculate overall semantic score from LLM evaluations."""
        if not evaluations:
            return 0.0
        
        # Weighted average of semantic scores
        total_score = 0.0
        total_weight = 0.0
        
        for evaluation in evaluations:
            # Weight based on confidence
            weight = evaluation.confidence
            
            # Combine faithfulness, accuracy, and clarity
            semantic_score = (
                evaluation.faithfulness_score * 0.5 +
                evaluation.accuracy_score * 0.3 +
                evaluation.clarity_score * 0.2
            )
            
            total_score += semantic_score * weight
            total_weight += weight
        
        return total_score / total_weight if total_weight > 0 else 0.0
    
    def _extract_service_from_path(self, file_path: str) -> str:
        """Extract service name from file path."""
        path_parts = file_path.lower().split('/')
        
        for part in path_parts:
            if part.endswith('-service'):
                return part.replace('-service', '')
            elif 'service' in part:
                return part
            elif part in ['api-gateway', 'config-server']:
                return part
        
        return 'unknown'
    
    # ... (rest of the methods from the original TutorialEvaluator)
    # I'll implement the remaining methods in the next part to keep this focused
    
    def _create_empty_result(self) -> TutorialEvaluationResult:
        """Create empty result when no documents are found."""
        return TutorialEvaluationResult(
            overall_score=0.0,
            completeness_score=0.0,
            structure_score=0.0,
            coverage_score=0.0,
            clarity_score=0.0,
            semantic_score=0.0,
            total_documents=0,
            total_sections=0,
            total_word_count=0,
            average_words_per_document=0,
            services_documented=set(),
            services_in_code=set(),
            service_coverage_percentage=0.0,
            concepts_covered=set(),
            technologies_covered=set(),
            documents_with_proper_structure=0,
            sections_with_code_examples=0,
            issues=["No tutorial documents found"],
            recommendations=["Create tutorial documentation to explain system architecture"],
            summary={}
        )
