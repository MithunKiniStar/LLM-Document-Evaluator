"""Language detection utilities."""

import os
from collections import Counter
from pathlib import Path


class LanguageDetector:
    """Utilities for detecting programming languages in codebases."""
    
    LANGUAGE_EXTENSIONS = {
        'python': ['.py', '.pyx', '.pyw'],
        'java': ['.java'],
        'javascript': ['.js', '.jsx'],
        'typescript': ['.ts', '.tsx'],
        'go': ['.go'],
        'rust': ['.rs'],
        'cpp': ['.cpp', '.cxx', '.cc', '.c++'],
        'c': ['.c'],
    }
    
    @classmethod
    def detect_language(cls, directory: str) -> str:
        """Detect the primary programming language in a directory."""
        extension_counts = Counter()
        
        for root, dirs, files in os.walk(directory):
            # Skip common non-source directories
            dirs[:] = [d for d in dirs if not d.startswith('.') and d not in ['node_modules', '__pycache__', 'target']]
            
            for file in files:
                file_path = Path(file)
                extension = file_path.suffix.lower()
                if extension:
                    extension_counts[extension] += 1
        
        # Find the most common language
        for language, extensions in cls.LANGUAGE_EXTENSIONS.items():
            total_count = sum(extension_counts[ext] for ext in extensions)
            if total_count > 0:
                extension_counts[language] = total_count
        
        # Get the most common language
        if extension_counts:
            most_common_lang = extension_counts.most_common(1)[0][0]
            if most_common_lang in cls.LANGUAGE_EXTENSIONS:
                return most_common_lang
        
        return 'python'  # Default fallback
