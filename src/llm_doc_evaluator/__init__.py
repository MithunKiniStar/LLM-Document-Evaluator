"""LLM Documentation Evaluator - A comprehensive tool for evaluating LLM-generated documentation."""

from .core.evaluator import DocumentationEvaluator
from .core.config import EvaluatorConfig
from .core.models import EvaluationResult

__version__ = "1.0.0"
__author__ = "Documentation Evaluation Team"
__email__ = "team@example.com"

__all__ = [
    "DocumentationEvaluator",
    "EvaluatorConfig", 
    "EvaluationResult",
]
