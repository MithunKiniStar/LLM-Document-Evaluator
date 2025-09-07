# LLM Documentation Evaluator

A comprehensive Python tool for evaluating the quality and accuracy of LLM-generated technical documentation against source code. This tool combines AST-based structural analysis with LLM-as-a-judge semantic evaluation to provide detailed insights into documentation completeness, accuracy, and potential hallucinations.

## Features

### 🔍 **Structural Completeness Analysis**
- **AST-based parsing** of Python and Java source code
- **Comprehensive artifact extraction**: classes, functions, methods, parameters, return types, exceptions
- **Documentation coverage mapping** between code and documentation
- **Missing documentation detection** with detailed reporting
- **Parameter and return type validation**

### 🧠 **Semantic Quality Evaluation (LLM-as-a-Judge)**
- **Factual accuracy assessment** using advanced language models
- **Hallucination detection** for invented methods, parameters, or behaviors
- **Content faithfulness scoring** on a 0-1 scale
- **Clarity and accuracy metrics** for each documented entity
- **Confidence scoring** for evaluation reliability

### 📊 **Comprehensive Reporting**
- **Multiple output formats**: Markdown, HTML, and JSON
- **Executive summary** with overall scores and status indicators
- **Detailed issue tracking** by file and artifact
- **Actionable recommendations** for documentation improvement
- **CI/CD integration** with appropriate exit codes

### 🛠 **Developer-Friendly Features**
- **Git repository support** with automatic cloning
- **Auto-language detection** (Python/Java)
- **Modular architecture** for easy extension
- **Parallel processing** for LLM evaluations
- **Rate limiting** to respect API constraints

## Installation

1. **Clone the repository:**
   ```bash
   git clone <repository-url>
   cd llm-documentation-evaluator
   ```

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Set up OpenAI API key** (for semantic evaluation):
   ```bash
   export OPENAI_API_KEY="your-api-key-here"
   ```
   
   Or create a `.env` file:
   ```
   OPENAI_API_KEY=your-api-key-here
   ```

## Quick Start

### Basic Usage

Evaluate documentation in your current project:

```bash
python doc_evaluator.py \\
  --code_dir=./src \\
  --doc_dir=./docs/generated
```

### Complete Example

```bash
python doc_evaluator.py \\
  --code_dir=./src \\
  --doc_dir=./docs/generated \\
  --output_report=./eval_report.md \\
  --language=python \\
  --report_format=html \\
  --verbose
```

### Git Repository Evaluation

```bash
python doc_evaluator.py \\
  --code_dir=https://github.com/user/repo.git \\
  --doc_dir=./docs \\
  --language=java
```

### CI/CD Integration

```bash
python doc_evaluator.py \\
  --code_dir=./src \\
  --doc_dir=./docs \\
  --ci_mode \\
  --output_report=./reports/doc_eval.md
```

## Command Line Options

| Option | Description | Default |
|--------|-------------|---------|
| `--code_dir` | Path to source code directory or git repository URL | **Required** |
| `--doc_dir` | Path to directory containing generated documentation | **Required** |
| `--output_report` | Path to write evaluation report | `./eval_report.md` |
| `--language` | Programming language (`python`, `java`, `auto`) | `auto` |
| `--report_format` | Report format (`markdown`, `html`, `json`) | `markdown` |
| `--ci_mode` | Enable CI-friendly output and exit codes | `False` |
| `--verbose` | Enable verbose logging | `False` |

## Architecture

The tool follows a modular architecture designed for extensibility:

```
src/
├── parsers/           # Code and documentation parsing
│   ├── code_parser.py     # AST-based code analysis
│   └── doc_parser.py      # Documentation extraction
├── evaluators/        # Evaluation engines
│   ├── structural_evaluator.py  # Completeness analysis
│   └── semantic_evaluator.py    # LLM-based quality assessment
├── reports/           # Report generation
│   └── report_generator.py      # Multi-format reporting
└── utils/             # Utilities
    ├── git_utils.py       # Git repository handling
    └── language_detector.py  # Auto-language detection
```

## Evaluation Methodology

### Structural Analysis

1. **AST Parsing**: Extract all code artifacts (classes, functions, methods) with their signatures
2. **Documentation Mapping**: Match documentation to code entities using similarity algorithms
3. **Completeness Scoring**: Calculate coverage and completeness metrics
4. **Issue Detection**: Identify missing parameters, return types, and exception documentation

### Semantic Analysis

1. **LLM Evaluation**: Use GPT-4 to assess documentation accuracy and faithfulness
2. **Hallucination Detection**: Identify invented or incorrect information
3. **Quality Scoring**: Rate faithfulness, accuracy, and clarity on 0-1 scales
4. **Confidence Assessment**: Evaluate LLM's confidence in its judgments

## Scoring System

### Overall Scores (0-100%)

- **🟢 Excellent (80-100%)**: Comprehensive and accurate documentation
- **🟡 Good (60-79%)**: Mostly complete with minor improvements needed
- **🟠 Needs Improvement (40-59%)**: Significant gaps requiring attention
- **🔴 Critical (0-39%)**: Major documentation issues

### Detailed Metrics

- **Coverage Score**: Percentage of code artifacts with documentation
- **Completeness Score**: Percentage of fully documented artifacts
- **Faithfulness Score**: Accuracy of documentation content (0-1)
- **Accuracy Score**: Technical correctness of details (0-1)
- **Clarity Score**: Readability and understandability (0-1)

## Sample Output

### Executive Summary
```
## Executive Summary

### Overall Scores
- **Structural Completeness**: 78.5%
- **Documentation Coverage**: 85.2%
- **Semantic Accuracy**: 72.3%
- **Faithfulness**: 81.7%

### Status
⚠️ **GOOD** - Documentation is mostly complete with some areas for improvement

### Critical Issues
- 3 public APIs lack documentation
- 1 documentation items contain hallucinated content
```

### Detailed Issues
```
### src/utils/parser.py
- **parse_config** (function, line 45): Missing parameter documentation: config_path
- **ConfigParser** (class, line 12): Missing return type documentation

### src/models/base.py
- **validate** (method, line 78): Documentation appears to be generic or placeholder
```

## CI/CD Integration

The tool supports CI/CD workflows with:

- **Exit codes**: Non-zero exit codes when issues are detected
- **JSON output**: Machine-readable results for automated processing
- **Configurable thresholds**: Set minimum quality scores for passing builds

### GitHub Actions Example

```yaml
name: Documentation Quality Check

on: [push, pull_request]

jobs:
  doc-eval:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      
      - name: Set up Python
        uses: actions/setup-python@v4
        with:
          python-version: '3.9'
      
      - name: Install dependencies
        run: pip install -r requirements.txt
      
      - name: Evaluate documentation
        env:
          OPENAI_API_KEY: ${{ secrets.OPENAI_API_KEY }}
        run: |
          python doc_evaluator.py \\
            --code_dir=./src \\
            --doc_dir=./docs \\
            --ci_mode \\
            --output_report=./doc_eval_report.md
      
      - name: Upload report
        uses: actions/upload-artifact@v3
        if: always()
        with:
          name: documentation-evaluation-report
          path: ./doc_eval_report.*
```

## Extending the Tool

### Adding New Languages

1. Create a new parser class inheriting from `BaseCodeParser`
2. Implement language-specific AST parsing logic
3. Register the parser in `CodeParserFactory`

```python
class GoCodeParser(BaseCodeParser):
    def get_file_extensions(self) -> List[str]:
        return ['.go']
    
    def parse_file(self, file_path: str) -> List[CodeArtifact]:
        # Implement Go-specific parsing
        pass
```

### Adding New Report Formats

1. Create a new generator class inheriting from `BaseReportGenerator`
2. Implement the `generate_report` method
3. Register in `ReportGeneratorFactory`

```python
class PDFReportGenerator(BaseReportGenerator):
    def generate_report(self, evaluation_results: Dict[str, Any], output_path: str) -> None:
        # Implement PDF generation
        pass
```

## Configuration

### Environment Variables

- `OPENAI_API_KEY`: Required for semantic evaluation
- `OPENAI_MODEL`: Model to use (default: `gpt-4`)
- `OPENAI_MAX_WORKERS`: Parallel evaluation workers (default: `3`)

### Advanced Configuration

Create a `config.yaml` file for advanced settings:

```yaml
evaluation:
  similarity_threshold: 0.7
  semantic_evaluation:
    enabled: true
    model: "gpt-4"
    temperature: 0.1
    max_workers: 3
    rate_limit_delay: 1.0
  
reporting:
  include_examples: true
  max_issues_per_file: 10
  
languages:
  python:
    skip_private: false
    include_docstrings: true
  java:
    skip_getters_setters: true
```

## Troubleshooting

### Common Issues

1. **"No OpenAI API key"**: Set the `OPENAI_API_KEY` environment variable
2. **"Language not detected"**: Use `--language` to specify explicitly
3. **"Permission denied" on git clone**: Ensure SSH keys are configured
4. **High API costs**: Reduce `max_workers` or use `--no-semantic` flag

### Performance Optimization

- Use `--no-semantic` to skip LLM evaluation for faster runs
- Reduce `max_workers` to avoid rate limiting
- Filter out test files and generated code
- Use local models with OpenAI-compatible APIs

## Contributing

1. Fork the repository
2. Create a feature branch: `git checkout -b feature/amazing-feature`
3. Make your changes and add tests
4. Run the test suite: `pytest`
5. Submit a pull request

### Development Setup

```bash
# Install development dependencies
pip install -r requirements-dev.txt

# Run tests
pytest tests/

# Run linting
black src/ tests/
flake8 src/ tests/

# Type checking
mypy src/
```

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## Acknowledgments

- OpenAI for providing the GPT models used in semantic evaluation
- The Python AST module for enabling comprehensive code analysis
- BeautifulSoup for robust HTML/XML parsing
- The open-source community for inspiration and best practices

---

**Built with ❤️ for better documentation quality**
