"""Code parsers for extracting artifacts from source code."""

from __future__ import annotations

import ast
import os
import re
import logging
from pathlib import Path
from typing import List, Dict, Any, Optional

from ..core.models import CodeArtifact


class CodeParserFactory:
    """Factory for creating language-specific code parsers."""
    
    @staticmethod
    def create_parser(language: str):
        """Create appropriate parser for the given language."""
        if language.lower() == 'python':
            return PythonCodeParser()
        elif language.lower() == 'java':
            return JavaCodeParser()
        else:
            raise ValueError(f"Unsupported language: {language}")


class BaseCodeParser:
    """Base class for code parsers."""
    
    def __init__(self):
        self.logger = logging.getLogger(self.__class__.__name__)
    
    def parse_directory(self, directory: str) -> List[CodeArtifact]:
        """Parse all source files in a directory."""
        artifacts = []
        
        for root, dirs, files in os.walk(directory):
            # Skip common non-source directories
            dirs[:] = [d for d in dirs if not d.startswith('.') and d not in ['node_modules', '__pycache__', 'target']]
            
            for file in files:
                if self._is_source_file(file):
                    file_path = os.path.join(root, file)
                    try:
                        file_artifacts = self.parse_file(file_path)
                        artifacts.extend(file_artifacts)
                        self.logger.debug(f"Parsed {len(file_artifacts)} artifacts from {file_path}")
                    except Exception as e:
                        self.logger.warning(f"Failed to parse {file_path}: {e}")
        
        return artifacts
    
    def _is_source_file(self, filename: str) -> bool:
        """Check if file is a source code file."""
        return False  # Override in subclasses
    
    def parse_file(self, file_path: str) -> List[CodeArtifact]:
        """Parse a single source file."""
        raise NotImplementedError("Subclasses must implement parse_file")


class PythonCodeParser(BaseCodeParser):
    """Comprehensive AST-based Python parser per architecture spec (3.1)."""
    
    def _is_source_file(self, filename: str) -> bool:
        return filename.endswith('.py')
    
    def parse_file(self, file_path: str) -> List[CodeArtifact]:
        """Parse Python file extracting modules, classes, functions, methods per architecture spec."""
        artifacts = []
        
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            tree = ast.parse(content)
            
            # Extract module-level information first
            module_artifact = self._parse_module(tree, file_path)
            artifacts.append(module_artifact)
            
            # Extract all code entities as specified in architecture
            for node in ast.walk(tree):
                if isinstance(node, ast.ClassDef):
                    class_artifact = self._parse_class(node, file_path)
                    artifacts.append(class_artifact)
                    
                    # Parse methods within the class
                    for item in node.body:
                        if isinstance(item, ast.FunctionDef):
                            method_artifact = self._parse_method(item, file_path, node.name)
                            artifacts.append(method_artifact)
                            
                elif isinstance(node, ast.FunctionDef) and not self._is_inside_class(node, tree):
                    function_artifact = self._parse_function(node, file_path)
                    artifacts.append(function_artifact)
            
        except Exception as e:
            self.logger.error(f"Error parsing Python file {file_path}: {e}")
        
        return artifacts
    
    def _parse_module(self, tree: ast.AST, file_path: str) -> CodeArtifact:
        """Parse module-level information per architecture spec."""
        imports = []
        module_docstring = ast.get_docstring(tree)
        
        # Extract imports
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imports.append(alias.name)
            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    imports.append(node.module)
        
        return CodeArtifact(
            name=Path(file_path).stem,
            type='module',
            file_path=file_path,
            line_number=1,
            docstring=module_docstring,
            imports=imports,
            parameters=[],
            return_type=None,
            exceptions=[]
        )
    
    def _parse_class(self, node: ast.ClassDef, file_path: str) -> CodeArtifact:
        """Parse class definition with comprehensive AST analysis per architecture spec."""
        # Extract inheritance hierarchy
        inheritance_hierarchy = []
        interfaces_implemented = []  # Python doesn't have interfaces, but protocols/ABCs
        
        for base in node.bases:
            if isinstance(base, ast.Name):
                inheritance_hierarchy.append(base.id)
            elif isinstance(base, ast.Attribute):
                # Handle cases like abc.ABC
                inheritance_hierarchy.append(ast.unparse(base) if hasattr(ast, 'unparse') else str(base))
        
        # Check for abstract methods to determine if it's abstract
        is_abstract = any(
            isinstance(decorator, ast.Name) and decorator.id == 'abstractmethod'
            for item in node.body
            if isinstance(item, ast.FunctionDef)
            for decorator in item.decorator_list
        )
        
        return CodeArtifact(
            name=node.name,
            type='class',
            file_path=file_path,
            line_number=node.lineno,
            docstring=ast.get_docstring(node),
            parent_module=Path(file_path).stem,
            inheritance_hierarchy=inheritance_hierarchy,
            interfaces_implemented=interfaces_implemented,
            is_abstract=is_abstract,
            parameters=[],
            return_type=None,
            exceptions=[]
        )
    
    def _parse_function(self, node: ast.FunctionDef, file_path: str) -> CodeArtifact:
        """Parse function definition with comprehensive analysis per architecture spec."""
        parameters = self._extract_parameters(node)
        return_type = self._extract_return_type(node)
        exceptions = self._extract_raised_exceptions(node)
        complexity_score = self._calculate_complexity_score(node)
        
        return CodeArtifact(
            name=node.name,
            type='function',
            file_path=file_path,
            line_number=node.lineno,
            parameters=parameters,
            return_type=return_type,
            exceptions=exceptions,
            docstring=ast.get_docstring(node),
            parent_module=Path(file_path).stem,
            complexity_score=complexity_score
        )
    
    def _parse_method(self, node: ast.FunctionDef, file_path: str, class_name: str) -> CodeArtifact:
        """Parse method definition with comprehensive analysis per architecture spec."""
        parameters = self._extract_parameters(node)
        return_type = self._extract_return_type(node)
        exceptions = self._extract_raised_exceptions(node)
        complexity_score = self._calculate_complexity_score(node)
        
        # Determine method properties
        is_static = 'staticmethod' in [d.id for d in node.decorator_list if isinstance(d, ast.Name)]
        is_abstract = 'abstractmethod' in [d.id for d in node.decorator_list if isinstance(d, ast.Name)]
        
        return CodeArtifact(
            name=node.name,
            type='method',
            file_path=file_path,
            line_number=node.lineno,
            parameters=parameters,
            return_type=return_type,
            exceptions=exceptions,
            docstring=ast.get_docstring(node),
            parent_class=class_name,
            parent_module=Path(file_path).stem,
            is_static=is_static,
            is_abstract=is_abstract,
            complexity_score=complexity_score
        )
    
    def _extract_parameters(self, node: ast.FunctionDef) -> List[Dict[str, Any]]:
        """Extract parameters from function definition."""
        parameters = []
        
        for arg in node.args.args:
            param = {'name': arg.arg}
            if arg.annotation:
                param['type'] = ast.unparse(arg.annotation) if hasattr(ast, 'unparse') else 'Any'
            parameters.append(param)
        
        return parameters
    
    def _extract_return_type(self, node: ast.FunctionDef) -> Optional[str]:
        """Extract return type annotation."""
        if node.returns:
            return ast.unparse(node.returns) if hasattr(ast, 'unparse') else 'Any'
        return None
    
    def _extract_raised_exceptions(self, node: ast.FunctionDef) -> List[str]:
        """Extract raised exceptions from function body per architecture spec."""
        exceptions = []
        
        for child_node in ast.walk(node):
            if isinstance(child_node, ast.Raise):
                if child_node.exc:
                    if isinstance(child_node.exc, ast.Call):
                        # Handle raise ExceptionClass()
                        if isinstance(child_node.exc.func, ast.Name):
                            exceptions.append(child_node.exc.func.id)
                        elif isinstance(child_node.exc.func, ast.Attribute):
                            exceptions.append(ast.unparse(child_node.exc.func) if hasattr(ast, 'unparse') else str(child_node.exc.func))
                    elif isinstance(child_node.exc, ast.Name):
                        # Handle raise exception_instance
                        exceptions.append(child_node.exc.id)
        
        return list(set(exceptions))  # Remove duplicates
    
    def _calculate_complexity_score(self, node: ast.FunctionDef) -> float:
        """Calculate complexity score for prioritizing documentation needs."""
        complexity_factors = 0
        
        # Count decision points and loops
        for child_node in ast.walk(node):
            if isinstance(child_node, (ast.If, ast.While, ast.For, ast.Try, ast.With)):
                complexity_factors += 1
            elif isinstance(child_node, ast.BoolOp):
                complexity_factors += len(child_node.values) - 1
        
        # Normalize to 0-1 scale (functions with >10 complexity factors get 1.0)
        return min(1.0, complexity_factors / 10.0)
    
    def _is_inside_class(self, func_node: ast.FunctionDef, tree: ast.AST) -> bool:
        """Check if function is inside a class."""
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                for item in node.body:
                    if item is func_node:
                        return True
        return False


class JavaCodeParser(BaseCodeParser):
    """Parser for Java source code - simplified implementation."""
    
    def _is_source_file(self, filename: str) -> bool:
        return filename.endswith('.java')
    
    def parse_file(self, file_path: str) -> List[CodeArtifact]:
        """Parse a Java source file using regex patterns."""
        artifacts = []
        
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # Parse classes
            class_matches = re.findall(
                r'(?:public\s+)?(?:abstract\s+)?class\s+(\w+).*?\{',
                content,
                re.MULTILINE | re.DOTALL
            )
            
            for class_name in class_matches:
                artifacts.append(CodeArtifact(
                    name=class_name,
                    type='class',
                    file_path=file_path,
                    line_number=self._find_line_number(content, class_name),
                    docstring=None,
                    parameters=[],
                    return_type=None,
                    exceptions=[]
                ))
            
            # Parse methods (simplified)
            method_matches = re.findall(
                r'(?:public|private|protected)\s+(?:static\s+)?(?:\w+\s+)?(\w+)\s*\([^)]*\)',
                content
            )
            
            for method_name in method_matches:
                if method_name not in class_matches:  # Avoid duplicating class names
                    artifacts.append(CodeArtifact(
                        name=method_name,
                        type='method',
                        file_path=file_path,
                        line_number=self._find_line_number(content, method_name),
                        docstring=None,
                        parameters=[],
                        return_type=None,
                        exceptions=[]
                    ))
                    
        except Exception as e:
            self.logger.error(f"Error parsing Java file {file_path}: {e}")
        
        return artifacts
    
    def _find_line_number(self, content: str, symbol: str) -> int:
        """Find line number of a symbol in content."""
        lines = content.split('\n')
        for i, line in enumerate(lines, 1):
            if symbol in line:
                return i
        return 1
