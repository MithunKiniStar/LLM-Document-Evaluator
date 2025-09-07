"""Main documentation evaluator orchestrating all evaluation components."""

from __future__ import annotations

import logging
import tempfile
import shutil
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from ..parsers import CodeParserFactory, DocumentationParser, TutorialDocumentationParser
from ..evaluators import StructuralEvaluator, SemanticEvaluator, TutorialEvaluator
from ..reports import ReportGeneratorFactory
from ..utils import GitUtils, LanguageDetector
from .config import EvaluatorConfig
from .models import (
    CodeArtifact,
    DocumentationArtifact,
    DocumentationType,
    EvaluationResult,
    Language,
    TutorialDocument,
)


class DocumentationEvaluator:
    """Main documentation evaluator class."""
    
    def __init__(self, config: EvaluatorConfig):
        """Initialize the evaluator with configuration."""
        self.config = config
        self.logger = self._setup_logging()
        
        # Validate complete configuration (including mandatory LLM)
        self.config.validate_configuration()
        
    def _setup_logging(self) -> logging.Logger:
        """Setup logging configuration."""
        logger = logging.getLogger(__name__)
        
        if not logger.handlers:
            handler = logging.StreamHandler()
            formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
            )
            handler.setFormatter(formatter)
            logger.addHandler(handler)
        
        logger.setLevel(logging.DEBUG if self.config.verbose else logging.INFO)
        return logger
    
    def evaluate(self) -> EvaluationResult:
        """Perform complete documentation evaluation."""
        self.logger.info("Starting documentation evaluation")
        
        # Handle git repositories
        local_code_dir, cleanup_needed = self._prepare_code_directory()
        
        try:
            # Parse source code
            code_artifacts = self._parse_source_code(local_code_dir)
            
            # Parse documentation and evaluate based on type
            if self.config.doc_type == DocumentationType.TUTORIAL:
                result = self._evaluate_tutorial_documentation(code_artifacts)
            else:
                result = self._evaluate_api_documentation(code_artifacts)
            
            # Generate reports
            self._generate_reports(result)
            
            self.logger.info("Documentation evaluation completed successfully")
            return result
            
        finally:
            if cleanup_needed:
                shutil.rmtree(local_code_dir, ignore_errors=True)
                self.logger.debug("Cleaned up temporary directory")
    
    def _prepare_code_directory(self) -> tuple[str, bool]:
        """Prepare code directory, handling git repositories if needed."""
        if self.config.code_dir.startswith(('http://', 'https://', 'git@')):
            self.logger.info(f"Cloning repository: {self.config.code_dir}")
            temp_dir = tempfile.mkdtemp(prefix="doc_eval_")
            try:
                GitUtils.clone_repository(self.config.code_dir, temp_dir)
                return temp_dir, True
            except Exception as e:
                shutil.rmtree(temp_dir, ignore_errors=True)
                raise ValueError(f"Failed to clone repository {self.config.code_dir}: {e}")
        
        return self.config.code_dir, False
    
    def _parse_source_code(self, code_dir: str) -> List[CodeArtifact]:
        """Parse source code to extract artifacts."""
        # Detect language if needed
        language = self.config.language
        if language == Language.AUTO:
            language = Language(LanguageDetector.detect_language(code_dir))
            self.logger.info(f"Auto-detected language: {language}")
        
        # Parse code
        self.logger.info("Parsing source code...")
        code_parser = CodeParserFactory.create_parser(language.value)
        code_artifacts = code_parser.parse_directory(code_dir)
        self.logger.info(f"Found {len(code_artifacts)} code artifacts")
        
        return code_artifacts
    
    def _evaluate_tutorial_documentation(self, code_artifacts: List[CodeArtifact]) -> EvaluationResult:
        """Evaluate tutorial documentation."""
        # Parse tutorial documentation
        self.logger.info("Parsing tutorial documentation...")
        tutorial_parser = TutorialDocumentationParser()
        tutorial_documents = tutorial_parser.parse_directory(self.config.doc_dir)
        self.logger.info(f"Found {len(tutorial_documents)} tutorial documents")
        
        # Perform tutorial evaluation (includes LLM-as-a-judge)
        self.logger.info("Performing tutorial documentation evaluation...")
        tutorial_evaluator = TutorialEvaluator(self.config)
        tutorial_result = tutorial_evaluator.evaluate(code_artifacts, tutorial_documents)
        
        return EvaluationResult(
            doc_type=DocumentationType.TUTORIAL,
            language=Language(self.config.language),
            code_dir=self.config.code_dir,
            doc_dir=self.config.doc_dir,
            tutorial_result=tutorial_result,
            total_code_artifacts=len(code_artifacts),
            total_doc_artifacts=len(tutorial_documents),
            evaluation_timestamp=datetime.now().isoformat(),
        )
    
    def _evaluate_api_documentation(self, code_artifacts: List[CodeArtifact]) -> EvaluationResult:
        """Evaluate API reference documentation."""
        # Parse API documentation
        self.logger.info("Parsing API documentation...")
        doc_parser = DocumentationParser()
        doc_artifacts = doc_parser.parse_directory(self.config.doc_dir)
        self.logger.info(f"Found {len(doc_artifacts)} documentation artifacts")
        
        # Perform structural evaluation
        self.logger.info("Performing structural completeness evaluation...")
        structural_evaluator = StructuralEvaluator(self.config)
        structural_result = structural_evaluator.evaluate(code_artifacts, doc_artifacts)
        
        # Perform semantic evaluation
        self.logger.info("Performing semantic/factual evaluation...")
        semantic_evaluator = SemanticEvaluator(self.config)
        semantic_result = semantic_evaluator.evaluate(code_artifacts, doc_artifacts)
        
        return EvaluationResult(
            doc_type=DocumentationType.API,
            language=Language(self.config.language),
            code_dir=self.config.code_dir,
            doc_dir=self.config.doc_dir,
            structural_result=structural_result,
            semantic_result=semantic_result,
            total_code_artifacts=len(code_artifacts),
            total_doc_artifacts=len(doc_artifacts),
            evaluation_timestamp=datetime.now().isoformat(),
        )
    
    def _generate_reports(self, result: EvaluationResult) -> None:
        """Generate evaluation reports."""
        self.logger.info(f"Generating {self.config.report_format.value} report...")
        
        report_generator = ReportGeneratorFactory.create_generator(
            self.config.report_format.value
        )
        
        # Convert result to dict for report generation
        report_data = self._prepare_report_data(result)
        
        report_generator.generate_report(report_data, self.config.output_report)
        self.logger.info(f"Report generated: {self.config.output_report}")
        
        # Generate JSON output for CI mode
        if self.config.ci_mode:
            json_output_path = Path(self.config.output_report).with_suffix('.json')
            json_generator = ReportGeneratorFactory.create_generator('json')
            json_generator.generate_report(report_data, str(json_output_path))
            self.logger.info(f"CI JSON report generated: {json_output_path}")
    
    def _prepare_report_data(self, result: EvaluationResult) -> dict:
        """Prepare evaluation result data for report generation."""
        report_data = {
            'metadata': {
                'code_dir': result.code_dir,
                'doc_dir': result.doc_dir,
                'language': result.language.value,
                'doc_type': result.doc_type.value,
                'total_code_artifacts': result.total_code_artifacts,
                'total_doc_artifacts': result.total_doc_artifacts,
                'evaluation_timestamp': result.evaluation_timestamp,
            }
        }
        
        if result.doc_type == DocumentationType.TUTORIAL and result.tutorial_result:
            report_data['tutorial'] = result.tutorial_result.dict()
        elif result.doc_type == DocumentationType.API:
            if result.structural_result:
                report_data['structural'] = result.structural_result.dict()
            if result.semantic_result:
                report_data['semantic'] = result.semantic_result.dict()
        
        return report_data
    
    def should_fail_ci(self, result: EvaluationResult) -> bool:
        """Determine if CI should fail based on evaluation results."""
        overall_score = result.get_overall_score()
        
        # Fail if overall score is below 70%
        if overall_score < 0.7:
            return True
        
        # Check for critical issues specific to documentation type
        if result.doc_type == DocumentationType.TUTORIAL and result.tutorial_result:
            # Fail if there are too many issues
            if len(result.tutorial_result.issues) > 5:
                return True
            
            # Fail if semantic score is too low (hallucinations)
            if result.tutorial_result.semantic_score < 0.6:
                return True
                
        elif result.doc_type == DocumentationType.API:
            if result.structural_result and result.structural_result.critical_issues > 0:
                return True
            
            if result.semantic_result and result.semantic_result.hallucinated_count > 0:
                return True
        
        return False
