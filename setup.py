"""Setup configuration for LLM Documentation Evaluator package."""

from setuptools import setup, find_packages
from pathlib import Path

# Read the contents of README file
this_directory = Path(__file__).parent
long_description = (this_directory / "README.md").read_text()

setup(
    name="llm-doc-evaluator",
    version="1.0.0",
    author="Documentation Evaluation Team",
    author_email="team@example.com",
    description="A comprehensive tool for evaluating LLM-generated technical documentation",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/example/llm-doc-evaluator",
    packages=find_packages(where="src"),
    package_dir={"": "src"},
    classifiers=[
        "Development Status :: 4 - Beta",
        "Intended Audience :: Developers",
        "License :: OSI Approved :: MIT License",
        "Operating System :: OS Independent",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.8",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Topic :: Software Development :: Documentation",
        "Topic :: Software Development :: Quality Assurance",
    ],
    python_requires=">=3.8",
    install_requires=[
        "openai>=1.0.0",
        "beautifulsoup4>=4.12.0",
        "markdown>=3.5.0",
        "pyyaml>=6.0",
        "python-docx>=0.8.11",
        "click>=8.0.0",
        "pydantic>=2.0.0",
        "rich>=13.0.0",
    ],
    extras_require={
        "dev": [
            "pytest>=7.0.0",
            "pytest-cov>=4.0.0",
            "black>=23.0.0",
            "flake8>=6.0.0",
            "mypy>=1.0.0",
            "pre-commit>=3.0.0",
        ]
    },
    entry_points={
        "console_scripts": [
            "doc-evaluator=llm_doc_evaluator.cli:main",
        ],
    },
    include_package_data=True,
    package_data={
        "llm_doc_evaluator": ["config/*.yaml", "templates/*.jinja2"],
    },
)
