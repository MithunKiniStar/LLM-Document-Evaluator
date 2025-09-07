"""Semantic evaluator using LLM-as-a-judge methodology."""

from __future__ import annotations

import json
import logging
import re
from typing import Dict, Any, List, Optional

import openai

from ..core.config import LLMConfig
from ..core.models import CodeArtifact, DocumentationArtifact


class LLMEvaluator:
    """LLM-as-a-judge evaluator for semantic quality assessment."""
    
    def __init__(self, config: LLMConfig):
        """Initialize LLM evaluator with Azure OpenAI or OpenAI support."""
        self.config = config
        self.logger = logging.getLogger(__name__)
        
        # Validate configuration first
        config.validate_configuration()
        
        # Initialize client based on provider
        if config.provider == "azure":
            self.client = openai.AzureOpenAI(
                api_key=config.azure_api_key,
                api_version=config.azure_api_version,
                azure_endpoint=config.azure_endpoint,
                timeout=config.timeout,
                max_retries=config.max_retries
            )
            # For Azure, we use the deployment name as the model
            self.model_name = config.azure_deployment_name
            self.logger.info(f"Initialized Azure OpenAI client with deployment: {self.model_name}")
            
        elif config.provider == "openai":
            client_kwargs = {
                "api_key": config.openai_api_key,
                "timeout": config.timeout,
                "max_retries": config.max_retries
            }
            if config.openai_organization:
                client_kwargs["organization"] = config.openai_organization
                
            self.client = openai.OpenAI(**client_kwargs)
            self.model_name = config.model
            self.logger.info(f"Initialized OpenAI client with model: {self.model_name}")
            
        else:
            raise ValueError(f"Unsupported provider: {config.provider}")
    
    def evaluate_content(self, prompt: str) -> Dict[str, Any]:
        """Evaluate content using LLM-as-a-judge."""
        try:
            response = self.client.chat.completions.create(
                model=self.model_name,
                messages=[
                    {"role": "system", "content": self._get_system_prompt()},
                    {"role": "user", "content": prompt}
                ],
                temperature=self.config.temperature,
                max_tokens=self.config.max_tokens
            )
            
            result = self._parse_llm_response(response.choices[0].message.content)
            return result
            
        except Exception as e:
            self.logger.error(f"Error during LLM evaluation: {e}")
            return self._get_fallback_result()
    
    def _get_system_prompt(self) -> str:
        """Get the system prompt for LLM evaluation."""
        return """You are an expert technical documentation reviewer with deep knowledge of software architecture and documentation best practices.

Your task is to evaluate documentation quality by comparing it against source code implementation. Use the LLM-as-a-judge methodology to assess:

1. **Faithfulness**: Does the documentation accurately represent the actual implementation?
2. **Technical Accuracy**: Are technical details, APIs, configurations correct?
3. **Clarity**: Is the documentation clear, well-structured, and educational?

**Evaluation Scale (0.0 to 1.0):**
- 0.9-1.0: Excellent - Highly accurate, clear, comprehensive
- 0.7-0.8: Good - Mostly accurate with minor issues
- 0.5-0.6: Fair - Some accuracy issues or unclear explanations
- 0.3-0.4: Poor - Significant inaccuracies or confusing content
- 0.0-0.2: Critical - Major hallucinations or completely incorrect

**Faithfulness Labels:**
- "faithful": Documentation accurately represents the implementation
- "incomplete": Documentation is accurate but missing important details
- "hallucinated": Documentation describes non-existent features or incorrect behavior

**Focus on detecting:**
- Hallucinated features, methods, or configurations
- Incorrect architectural descriptions
- Outdated or inconsistent information
- Missing critical details about actual implementation

Respond ONLY in valid JSON format with the required fields. Be strict about hallucinations and technical accuracy."""
    
    def _parse_llm_response(self, response: str) -> Dict[str, Any]:
        """Parse LLM response into structured data."""
        try:
            # Try to extract JSON from the response
            json_match = re.search(r'\{.*\}', response, re.DOTALL)
            if json_match:
                json_str = json_match.group(0)
                result = json.loads(json_str)
                
                # Validate required fields
                required_fields = [
                    'faithfulness_score', 'faithfulness_label', 'accuracy_score', 
                    'clarity_score', 'confidence'
                ]
                
                for field in required_fields:
                    if field not in result:
                        result[field] = 0.5  # Default value
                
                # Ensure lists exist
                for field in ['issues', 'strengths', 'suggestions']:
                    if field not in result:
                        result[field] = []
                
                # Validate score ranges
                for score_field in ['faithfulness_score', 'accuracy_score', 'clarity_score', 'confidence']:
                    if score_field in result:
                        result[score_field] = max(0.0, min(1.0, float(result[score_field])))
                
                # Validate faithfulness label
                if result.get('faithfulness_label') not in ['faithful', 'incomplete', 'hallucinated']:
                    result['faithfulness_label'] = 'incomplete'
                
                return result
            else:
                return self._fallback_parse_response(response)
                
        except (json.JSONDecodeError, ValueError) as e:
            self.logger.warning(f"Failed to parse LLM JSON response: {e}")
            return self._fallback_parse_response(response)
    
    def _fallback_parse_response(self, response: str) -> Dict[str, Any]:
        """Fallback parsing when JSON parsing fails."""
        result = self._get_fallback_result()
        
        # Try to extract scores using regex
        score_patterns = [
            (r'faithfulness[:\s]+([0-9.]+)', 'faithfulness_score'),
            (r'accuracy[:\s]+([0-9.]+)', 'accuracy_score'),
            (r'clarity[:\s]+([0-9.]+)', 'clarity_score'),
        ]
        
        for pattern, key in score_patterns:
            match = re.search(pattern, response.lower())
            if match:
                try:
                    result[key] = max(0.0, min(1.0, float(match.group(1))))
                except ValueError:
                    pass
        
        # Look for faithfulness label
        if 'hallucinated' in response.lower() or 'hallucination' in response.lower():
            result['faithfulness_label'] = 'hallucinated'
        elif 'faithful' in response.lower() and 'not faithful' not in response.lower():
            result['faithfulness_label'] = 'faithful'
        else:
            result['faithfulness_label'] = 'incomplete'
        
        # Extract issues and suggestions from text
        if 'issue' in response.lower():
            result['issues'] = ['Issues found in content (see full evaluation)']
        
        if 'recommend' in response.lower() or 'suggest' in response.lower():
            result['suggestions'] = ['Improvements recommended (see full evaluation)']
        
        return result
    
    def _get_fallback_result(self) -> Dict[str, Any]:
        """Get fallback result when LLM evaluation fails."""
        return {
            'faithfulness_score': 0.5,
            'faithfulness_label': 'incomplete',
            'accuracy_score': 0.5,
            'clarity_score': 0.5,
            'issues': ['LLM evaluation failed - manual review recommended'],
            'strengths': [],
            'suggestions': ['Review documentation manually for accuracy'],
            'confidence': 0.3
        }


class SemanticEvaluator:
    """Semantic evaluator for API documentation using LLM-as-a-judge."""
    
    def __init__(self, config):
        """Initialize semantic evaluator."""
        self.config = config
        self.logger = logging.getLogger(__name__)
        
        self.llm_evaluator = LLMEvaluator(config.llm) if config.llm.api_key else None
        
        if not self.llm_evaluator:
            self.logger.warning("No LLM configuration - semantic evaluation will be skipped")
    
    def evaluate(self, code_artifacts: List[CodeArtifact], 
                 doc_artifacts: List[DocumentationArtifact]) -> Dict[str, Any]:
        """Evaluate semantic quality of API documentation."""
        if not self.llm_evaluator:
            return self._create_empty_result()
        
        # Create evaluation pairs
        evaluation_pairs = self._create_evaluation_pairs(code_artifacts, doc_artifacts)
        
        # Evaluate each pair
        evaluations = []
        for code_artifact, doc_artifact in evaluation_pairs:
            evaluation = self._evaluate_single_pair(code_artifact, doc_artifact)
            if evaluation:
                evaluations.append(evaluation)
        
        # Calculate aggregate scores and results
        return self._aggregate_results(evaluations)
    
    def _create_evaluation_pairs(self, code_artifacts: List[CodeArtifact], 
                                doc_artifacts: List[DocumentationArtifact]) -> List[tuple]:
        """Create pairs for evaluation."""
        pairs = []
        
        # Simple name-based matching for now
        for code_artifact in code_artifacts:
            best_match = None
            best_similarity = 0.0
            
            for doc_artifact in doc_artifacts:
                similarity = self._calculate_name_similarity(code_artifact.name, doc_artifact.name)
                if similarity > best_similarity:
                    best_match = doc_artifact
                    best_similarity = similarity
            
            if best_match and best_similarity >= 0.8:
                pairs.append((code_artifact, best_match))
        
        return pairs
    
    def _calculate_name_similarity(self, name1: str, name2: str) -> float:
        """Calculate similarity between two names."""
        if name1.lower() == name2.lower():
            return 1.0
        elif name1.lower() in name2.lower() or name2.lower() in name1.lower():
            return 0.8
        else:
            return 0.0
    
    def _evaluate_single_pair(self, code_artifact: CodeArtifact, 
                             doc_artifact: DocumentationArtifact) -> Optional[Dict[str, Any]]:
        """Evaluate a single code-documentation pair."""
        prompt = self._create_api_evaluation_prompt(code_artifact, doc_artifact)
        return self.llm_evaluator.evaluate_content(prompt)
    
    def _create_api_evaluation_prompt(self, code_artifact: CodeArtifact, 
                                     doc_artifact: DocumentationArtifact) -> str:
        """Create evaluation prompt for API documentation."""
        prompt = f"""
Evaluate this API documentation against the actual code implementation:

**Code Artifact:**
- Name: {code_artifact.name}
- Type: {code_artifact.type}
- File: {code_artifact.file_path}
- Parameters: {code_artifact.parameters}
- Return Type: {code_artifact.return_type}
- Exceptions: {code_artifact.exceptions}
- Docstring: {code_artifact.docstring}

**Documentation:**
- Name: {doc_artifact.name}
- Content: {doc_artifact.content}
- Parameters: {doc_artifact.parameters}
- Return Info: {doc_artifact.return_info}

Evaluate:
1. Does the documentation accurately describe the code's behavior?
2. Are parameters and return types correctly documented?
3. Are exceptions properly documented?
4. Is the documentation clear and helpful?

Respond in JSON format:
{{
  "faithfulness_score": float,
  "faithfulness_label": "faithful|incomplete|hallucinated",
  "accuracy_score": float,
  "clarity_score": float,
  "issues": [list of problems],
  "strengths": [list of good aspects],
  "suggestions": [list of improvements],
  "confidence": float
}}
"""
        return prompt
    
    def _aggregate_results(self, evaluations: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Aggregate individual evaluation results."""
        if not evaluations:
            return self._create_empty_result()
        
        # Calculate averages
        total_faithfulness = sum(e.get('faithfulness_score', 0) for e in evaluations)
        total_accuracy = sum(e.get('accuracy_score', 0) for e in evaluations)
        total_clarity = sum(e.get('clarity_score', 0) for e in evaluations)
        
        avg_faithfulness = total_faithfulness / len(evaluations)
        avg_accuracy = total_accuracy / len(evaluations)
        avg_clarity = total_clarity / len(evaluations)
        
        # Overall score
        overall_score = (avg_faithfulness * 0.5 + avg_accuracy * 0.3 + avg_clarity * 0.2)
        
        # Count labels
        label_counts = {'faithful': 0, 'incomplete': 0, 'hallucinated': 0}
        for evaluation in evaluations:
            label = evaluation.get('faithfulness_label', 'incomplete')
            label_counts[label] += 1
        
        return {
            'overall_score': overall_score,
            'faithfulness_score': avg_faithfulness,
            'accuracy_score': avg_accuracy,
            'clarity_score': avg_clarity,
            'faithful_count': label_counts['faithful'],
            'incomplete_count': label_counts['incomplete'],
            'hallucinated_count': label_counts['hallucinated'],
            'summary': {
                'total_evaluations': len(evaluations),
                'label_distribution': label_counts
            },
            'recommendations': self._generate_semantic_recommendations(evaluations)
        }
    
    def _generate_semantic_recommendations(self, evaluations: List[Dict[str, Any]]) -> List[str]:
        """Generate recommendations based on semantic evaluation results."""
        recommendations = []
        
        hallucinated_count = sum(1 for e in evaluations if e.get('faithfulness_label') == 'hallucinated')
        if hallucinated_count > 0:
            recommendations.append(f"Review and correct {hallucinated_count} items with hallucinated content")
        
        low_accuracy_count = sum(1 for e in evaluations if e.get('accuracy_score', 1.0) < 0.6)
        if low_accuracy_count > 0:
            recommendations.append(f"Improve technical accuracy of {low_accuracy_count} items")
        
        return recommendations
    
    def _create_empty_result(self) -> Dict[str, Any]:
        """Create empty result when evaluation is skipped."""
        return {
            'overall_score': 0.0,
            'faithfulness_score': 0.0,
            'accuracy_score': 0.0,
            'clarity_score': 0.0,
            'faithful_count': 0,
            'incomplete_count': 0,
            'hallucinated_count': 0,
            'summary': {'note': 'Semantic evaluation skipped - no LLM configuration'},
            'recommendations': ['Configure LLM settings to enable semantic evaluation']
        }
