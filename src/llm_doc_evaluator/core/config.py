"""Configuration management for the documentation evaluator."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml
from pydantic import BaseModel, Field, validator

from .models import DocumentationType, Language, ReportFormat


class LLMConfig(BaseModel):
    """Configuration for LLM evaluation - REQUIRED for all evaluations."""
    
    provider: str = Field(default="azure", description="LLM provider: 'azure' or 'openai'")
    
    # Azure OpenAI Configuration (Production Recommended)
    azure_endpoint: Optional[str] = Field(default=None, description="Azure OpenAI endpoint URL")
    azure_api_key: Optional[str] = Field(default=None, description="Azure OpenAI API key")
    azure_api_version: str = Field(default="2024-02-15-preview", description="Azure API version")
    azure_deployment_name: Optional[str] = Field(default=None, description="Azure deployment name")
    
    # OpenAI Configuration (Fallback)
    openai_api_key: Optional[str] = Field(default=None, description="OpenAI API key")
    openai_organization: Optional[str] = Field(default=None, description="OpenAI organization ID")
    
    # Model Configuration
    model: str = Field(default="gpt-4", description="Model name to use")
    temperature: float = Field(default=0.1, ge=0.0, le=2.0, description="Temperature for LLM responses")
    max_tokens: int = Field(default=1500, ge=100, le=4000, description="Maximum tokens per response")
    
    # Performance Configuration
    max_workers: int = Field(default=3, ge=1, le=10, description="Parallel LLM evaluation workers")
    rate_limit_delay: float = Field(default=1.0, ge=0.1, le=10.0, description="Delay between API calls")
    timeout: int = Field(default=60, ge=10, le=300, description="Request timeout in seconds")
    max_retries: int = Field(default=3, ge=1, le=5, description="Maximum retry attempts")
    
    def validate_configuration(self) -> None:
        """Validate that required credentials are provided based on provider."""
        if self.provider == "azure":
            missing_fields = []
            if not self.azure_endpoint:
                missing_fields.append("azure_endpoint")
            if not self.azure_api_key:
                missing_fields.append("azure_api_key") 
            if not self.azure_deployment_name:
                missing_fields.append("azure_deployment_name")
            
            if missing_fields:
                raise ValueError(
                    f"Azure OpenAI configuration incomplete. Missing required fields: {', '.join(missing_fields)}. "
                    "Please provide these in your configuration file."
                )
                
        elif self.provider == "openai":
            if not self.openai_api_key:
                raise ValueError(
                    "OpenAI API key is required when using 'openai' provider. "
                    "Please provide 'openai_api_key' in your configuration file."
                )
        else:
            raise ValueError(f"Unsupported LLM provider: {self.provider}. Use 'azure' or 'openai'.")
    
    @classmethod
    def load_from_config_file(cls, config_path: Path) -> LLMConfig:
        """Load LLM configuration from file with validation."""
        if not config_path.exists():
            raise ValueError(
                f"LLM configuration file not found: {config_path}. "
                "LLM evaluation is mandatory. Please create a configuration file with your credentials."
            )
        
        with open(config_path, 'r') as f:
            config_data = yaml.safe_load(f)
        
        llm_config = config_data.get('llm', {})
        if not llm_config:
            raise ValueError(
                "No 'llm' configuration section found in config file. "
                "LLM evaluation is mandatory. Please add LLM credentials to your configuration."
            )
        
        instance = cls(**llm_config)
        instance.validate_configuration()
        return instance


class ParsingConfig(BaseModel):
    """Configuration for code and documentation parsing."""
    
    # Code parsing
    skip_test_files: bool = True
    skip_generated_files: bool = True
    max_file_size_mb: float = Field(default=10.0, gt=0)
    
    # Documentation parsing
    supported_doc_extensions: List[str] = Field(
        default=['.md', '.markdown', '.html', '.rst', '.txt']
    )
    min_word_count_threshold: int = Field(default=50, ge=1)


class EvaluationConfig(BaseModel):
    """Configuration for evaluation criteria."""
    
    # Structural evaluation
    similarity_threshold: float = Field(default=0.7, ge=0.0, le=1.0)
    min_words_per_document: int = Field(default=500, ge=100)
    min_sections_per_document: int = Field(default=3, ge=1)
    min_code_examples_ratio: float = Field(default=0.3, ge=0.0, le=1.0)
    
    # Semantic evaluation weights
    faithfulness_weight: float = Field(default=0.4, ge=0.0, le=1.0)
    accuracy_weight: float = Field(default=0.3, ge=0.0, le=1.0)
    clarity_weight: float = Field(default=0.3, ge=0.0, le=1.0)
    
    # Tutorial evaluation weights
    completeness_weight: float = Field(default=0.25, ge=0.0, le=1.0)
    structure_weight: float = Field(default=0.25, ge=0.0, le=1.0)
    coverage_weight: float = Field(default=0.25, ge=0.0, le=1.0)
    semantic_weight: float = Field(default=0.25, ge=0.0, le=1.0)
    
    def validate_weights(self) -> None:
        """Validate that all weights sum to 1.0."""
        # Validate semantic weights
        semantic_weights = [
            self.faithfulness_weight,
            self.accuracy_weight, 
            self.clarity_weight
        ]
        if abs(sum(semantic_weights) - 1.0) > 0.01:
            raise ValueError("Semantic evaluation weights must sum to 1.0")
        
        # Validate tutorial weights
        tutorial_weights = [
            self.completeness_weight,
            self.structure_weight,
            self.coverage_weight,
            self.semantic_weight
        ]
        if abs(sum(tutorial_weights) - 1.0) > 0.01:
            raise ValueError("Tutorial evaluation weights must sum to 1.0")


class ReportConfig(BaseModel):
    """Configuration for report generation."""
    
    include_detailed_issues: bool = True
    max_issues_per_file: int = Field(default=10, ge=1)
    include_code_snippets: bool = True
    include_recommendations: bool = True
    
    # HTML report styling
    html_theme: str = "default"
    include_charts: bool = True


class EvaluatorConfig(BaseModel):
    """Main configuration for the documentation evaluator."""
    
    # Input/Output
    code_dir: str
    doc_dir: str
    output_report: str = "./evaluation_report.md"
    
    # Evaluation settings
    doc_type: DocumentationType = DocumentationType.TUTORIAL
    language: Language = Language.AUTO
    report_format: ReportFormat = ReportFormat.MARKDOWN
    
    # Component configurations - LLM is MANDATORY
    llm: Optional[LLMConfig] = Field(default=None, description="LLM configuration - REQUIRED for evaluation")
    parsing: ParsingConfig = Field(default_factory=ParsingConfig)
    evaluation: EvaluationConfig = Field(default_factory=EvaluationConfig)
    reporting: ReportConfig = Field(default_factory=ReportConfig)
    
    # Runtime settings
    ci_mode: bool = False
    verbose: bool = False
    
    @classmethod
    def from_file(cls, config_path: Path, **overrides) -> EvaluatorConfig:
        """Load configuration from YAML file with optional overrides."""
        if not config_path.exists():
            raise ValueError(f"Configuration file not found: {config_path}")
            
        with open(config_path, 'r') as f:
            config_data = yaml.safe_load(f)
        
        # Merge with overrides
        config_data.update(overrides)
        
        # Load LLM config separately with validation
        if 'llm' in config_data:
            config_data['llm'] = LLMConfig(**config_data['llm'])
            config_data['llm'].validate_configuration()
        
        # Create instance
        instance = cls(**config_data)
        
        # Validate evaluation weights if present
        if hasattr(instance, 'evaluation') and instance.evaluation:
            instance.evaluation.validate_weights()
        
        return instance
    
    @classmethod
    def from_args(cls, config_file_path: Optional[Path] = None, **kwargs) -> EvaluatorConfig:
        """Create configuration from command line arguments - REQUIRES config file for LLM."""
        if not config_file_path:
            raise ValueError(
                "Configuration file is required for LLM credentials. "
                "Please provide --config-file with your Azure OpenAI or OpenAI credentials."
            )
        
        # Load config from file with CLI overrides
        return cls.from_file(config_file_path, **kwargs)
    
    def to_file(self, config_path: Path) -> None:
        """Save configuration to YAML file."""
        with open(config_path, 'w') as f:
            yaml.dump(self.dict(), f, default_flow_style=False, indent=2)
    
    def merge_with_file(self, config_path: Path) -> EvaluatorConfig:
        """Merge current config with config from file."""
        if config_path.exists():
            file_config = self.from_file(config_path)
            # Merge logic: file config overrides current config
            merged_data = self.dict()
            merged_data.update(file_config.dict(exclude_unset=True))
            return EvaluatorConfig(**merged_data)
        return self
    
    def validate_configuration(self) -> None:
        """Validate complete configuration including mandatory LLM setup."""
        # Validate LLM configuration is present and valid
        if not self.llm:
            raise ValueError(
                "LLM configuration is mandatory for documentation evaluation. "
                "Please provide a configuration file with Azure OpenAI or OpenAI credentials."
            )
        
        # Validate LLM configuration
        self.llm.validate_configuration()
        
        # Validate paths
        self.validate_paths()
    
    def validate_paths(self) -> None:
        """Validate that required paths exist."""
        code_path = Path(self.code_dir)
        doc_path = Path(self.doc_dir)
        
        if not code_path.exists():
            raise ValueError(f"Code directory does not exist: {self.code_dir}")
        
        if not doc_path.exists():
            raise ValueError(f"Documentation directory does not exist: {self.doc_dir}")
        
        # Create output directory if it doesn't exist
        output_path = Path(self.output_report)
        output_path.parent.mkdir(parents=True, exist_ok=True)
