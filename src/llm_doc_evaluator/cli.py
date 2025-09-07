"""Command-line interface for the LLM Documentation Evaluator."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Optional

import click
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.panel import Panel
from rich.text import Text

from .core.config import EvaluatorConfig
from .core.evaluator import DocumentationEvaluator
from .core.models import DocumentationType, Language, ReportFormat

console = Console()


@click.command()
@click.option(
    '--code-dir',
    required=True,
    help='Path to source code directory or git repository URL'
)
@click.option(
    '--doc-dir', 
    required=True,
    help='Path to directory containing generated documentation'
)
@click.option(
    '--output-report',
    default='./evaluation_report.md',
    help='Path to write evaluation report (default: ./evaluation_report.md)'
)
@click.option(
    '--doc-type',
    type=click.Choice(['api', 'tutorial']),
    default='tutorial',
    help='Type of documentation to evaluate (default: tutorial)'
)
@click.option(
    '--language',
    type=click.Choice(['python', 'java', 'auto']),
    default='auto',
    help='Programming language to analyze (default: auto-detect)'
)
@click.option(
    '--report-format',
    type=click.Choice(['markdown', 'html', 'json']),
    default='markdown',
    help='Report output format (default: markdown)'
)
@click.option(
    '--config-file',
    required=True,
    type=click.Path(exists=True, path_type=Path),
    help='Path to configuration YAML file (REQUIRED for LLM credentials)'
)
@click.option(
    '--ci-mode',
    is_flag=True,
    help='Enable CI-friendly output format and exit codes'
)
@click.option(
    '--verbose', '-v',
    is_flag=True,
    help='Enable verbose logging'
)
@click.version_option(version='1.0.0')
def main(
    code_dir: str,
    doc_dir: str,
    output_report: str,
    doc_type: str,
    language: str,
    report_format: str,
    config_file: Path,  # Now required, not optional
    ci_mode: bool,
    verbose: bool
) -> None:
    """
    Evaluate LLM-generated technical documentation quality and accuracy.
    
    This tool combines structural completeness analysis with LLM-as-a-judge 
    semantic evaluation to provide comprehensive documentation assessment.
    
    Examples:
    
    \b
    # Evaluate tutorial documentation (config file required)
    doc-evaluator \\
      --code-dir=./src \\
      --doc-dir=./docs/tutorials \\
      --config-file=./config.yaml
    
    \b
    # Evaluate API documentation with custom output
    doc-evaluator \\
      --code-dir=./src \\
      --doc-dir=./docs/api \\
      --doc-type=api \\
      --output-report=./reports/api_eval.html \\
      --report-format=html \\
      --config-file=./config.yaml
    
    \b
    # CI/CD integration with Azure OpenAI
    doc-evaluator \\
      --code-dir=https://github.com/user/repo.git \\
      --doc-dir=./docs \\
      --config-file=./azure-config.yaml \\
      --ci-mode
    """
    try:
        # Create configuration
        config_args = {
            'code_dir': code_dir,
            'doc_dir': doc_dir,
            'output_report': output_report,
            'doc_type': DocumentationType(doc_type),
            'language': Language(language),
            'report_format': ReportFormat(report_format),
            'ci_mode': ci_mode,
            'verbose': verbose
        }
        
        # Load configuration from required config file
        config = EvaluatorConfig.from_args(config_file_path=config_file, **config_args)
        
        # Display startup banner (unless in CI mode)
        if not ci_mode:
            _display_banner(config)
        
        # Run evaluation with progress display
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console,
            disable=ci_mode  # Disable progress in CI mode
        ) as progress:
            
            if not ci_mode:
                task = progress.add_task("Initializing evaluator...", total=None)
            
            evaluator = DocumentationEvaluator(config)
            
            if not ci_mode:
                progress.update(task, description="Running evaluation...")
            
            result = evaluator.evaluate()
            
            if not ci_mode:
                progress.update(task, description="Generating reports...")
                progress.remove_task(task)
        
        # Display results
        if not ci_mode:
            _display_results(result, config)
        
        # Handle CI mode exit codes
        if ci_mode:
            exit_code = 1 if evaluator.should_fail_ci(result) else 0
            console.print(f"CI evaluation {'FAILED' if exit_code else 'PASSED'}")
            sys.exit(exit_code)
        
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        if verbose:
            console.print_exception()
        sys.exit(1)


def _display_banner(config: EvaluatorConfig) -> None:
    """Display startup banner with configuration."""
    title = Text("LLM Documentation Evaluator", style="bold blue")
    
    config_text = f"""
    📁 Code Directory: {config.code_dir}
    📚 Documentation: {config.doc_dir}
    📄 Report Output: {config.output_report}
    🔍 Documentation Type: {config.doc_type.value.title()}
    🗣️  Language: {config.language.value.title()}
    📊 Report Format: {config.report_format.value.title()}
    """
    
    panel = Panel(
        config_text.strip(),
        title=title,
        border_style="blue",
        padding=(1, 2)
    )
    
    console.print()
    console.print(panel)
    console.print()


def _display_results(result, config: EvaluatorConfig) -> None:
    """Display evaluation results in a nice format."""
    overall_score = result.get_overall_score()
    
    # Determine status and color
    if overall_score >= 0.8:
        status = "EXCELLENT"
        color = "green"
        emoji = "✅"
    elif overall_score >= 0.6:
        status = "GOOD"
        color = "yellow"
        emoji = "⚠️"
    elif overall_score >= 0.4:
        status = "NEEDS IMPROVEMENT"
        color = "yellow"
        emoji = "❌"
    else:
        status = "CRITICAL"
        color = "red" 
        emoji = "🚨"
    
    # Create results panel
    results_text = f"""
    {emoji} Overall Score: {overall_score:.1%}
    📊 Status: {status}
    
    📋 Summary:
    """
    
    if config.doc_type == DocumentationType.TUTORIAL and result.tutorial_result:
        results_text += f"""
    • Content Completeness: {result.tutorial_result.completeness_score:.1%}
    • Document Structure: {result.tutorial_result.structure_score:.1%}
    • Coverage Score: {result.tutorial_result.coverage_score:.1%}
    • Semantic Quality: {result.tutorial_result.semantic_score:.1%}
    • Total Documents: {result.tutorial_result.total_documents}
    • Word Count: {result.tutorial_result.total_word_count:,}
    """
    
    elif config.doc_type == DocumentationType.API:
        if result.structural_result and result.semantic_result:
            results_text += f"""
    • Structural Completeness: {result.structural_result.overall_score:.1%}
    • Semantic Accuracy: {result.semantic_result.overall_score:.1%}
    • Documentation Coverage: {result.structural_result.coverage_score:.1%}
    • Critical Issues: {result.structural_result.critical_issues}
    """
    
    results_text += f"""
    
    📄 Report Generated: {config.output_report}
    """
    
    panel = Panel(
        results_text.strip(),
        title="[bold]Evaluation Results[/bold]",
        border_style=color,
        padding=(1, 2)
    )
    
    console.print(panel)
    
    # Display recommendations
    recommendations = result.get_recommendations()
    if recommendations:
        console.print("\n[bold]🔧 Recommendations:[/bold]")
        for i, rec in enumerate(recommendations[:5], 1):  # Show top 5
            console.print(f"  {i}. {rec}")
        
        if len(recommendations) > 5:
            console.print(f"  ... and {len(recommendations) - 5} more (see full report)")
    
    console.print()


if __name__ == '__main__':
    main()
