"""Documentation parser for API reference documentation."""

from __future__ import annotations

import os
import re
import logging
from typing import List, Optional

from ..core.models import DocumentationArtifact


class DocumentationParser:
    """Comprehensive documentation parser that maps sections to code entities per architecture spec (3.2)."""
    
    def __init__(self):
        self.logger = logging.getLogger(self.__class__.__name__)
        self.supported_extensions = ['.md', '.markdown', '.html', '.rst', '.txt']
    
    def parse_directory(self, directory: str) -> List[DocumentationArtifact]:
        """Parse all documentation files mapping sections to code entities."""
        artifacts = []
        
        for root, dirs, files in os.walk(directory):
            # Skip hidden directories
            dirs[:] = [d for d in dirs if not d.startswith('.')]
            
            for file in files:
                if any(file.endswith(ext) for ext in self.supported_extensions):
                    file_path = os.path.join(root, file)
                    try:
                        file_artifacts = self.parse_file(file_path)
                        artifacts.extend(file_artifacts)
                        self.logger.debug(f"Parsed {len(file_artifacts)} artifacts from {file_path}")
                    except Exception as e:
                        self.logger.warning(f"Failed to parse {file_path}: {e}")
        
        return artifacts
    
    def parse_file(self, file_path: str) -> List[DocumentationArtifact]:
        """Parse documentation file extracting mapped sections per architecture spec."""
        artifacts = []
        
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # Enhanced parsing for comprehensive section mapping
            artifacts.extend(self._parse_api_documentation(content, file_path))
                
        except Exception as e:
            self.logger.error(f"Error parsing documentation file {file_path}: {e}")
        
        return artifacts
    
    def _parse_api_documentation(self, content: str, file_path: str) -> List[DocumentationArtifact]:
        """Parse API documentation mapping sections to code entities."""
        artifacts = []
        
        # Look for documented entities (classes, functions, methods)
        entity_patterns = [
            (r'^#{1,6}\s+(?:Class|class)\s+`?([A-Za-z_]\w*)`?', 'class'),
            (r'^#{1,6}\s+(?:Function|function)\s+`?([A-Za-z_]\w*)`?', 'function'),
            (r'^#{1,6}\s+(?:Method|method)\s+`?([A-Za-z_]\w*)`?', 'method'),
            (r'^#{1,6}\s+`([A-Za-z_]\w*(?:\([^)]*\))?)`', 'function'),  # Generic code blocks
        ]
        
        for pattern, entity_type in entity_patterns:
            for match in re.finditer(pattern, content, re.MULTILINE | re.IGNORECASE):
                name = match.group(1)
                if '(' in name:
                    name = name.split('(')[0]
                
                # Extract comprehensive section content
                section_content = self._extract_comprehensive_section(content, match.start())
                
                # Analyze section for required documentation elements
                artifact = self._create_comprehensive_artifact(
                    name, entity_type, file_path, section_content, match.start()
                )
                artifacts.append(artifact)
        
        return artifacts
    
    def _create_comprehensive_artifact(self, name: str, entity_type: str, file_path: str, 
                                     section_content: str, start_pos: int) -> DocumentationArtifact:
        """Create comprehensive documentation artifact with completeness analysis."""
        
        # Extract and analyze required sections per architecture spec (3.3)
        summary = self._extract_summary(section_content)
        parameters = self._extract_documented_parameters(section_content)
        return_info = self._extract_return_documentation(section_content)
        exceptions_documented = self._extract_documented_exceptions(section_content)
        examples = self._extract_usage_examples(section_content)
        
        # Determine completeness flags
        has_summary = bool(summary and len(summary.strip()) > 20)  # Minimum meaningful summary
        has_parameter_descriptions = bool(parameters)
        has_return_description = bool(return_info and len(return_info.strip()) > 10)
        has_exception_descriptions = bool(exceptions_documented)
        has_usage_examples = bool(examples)
        
        # Extract tutorial-specific context
        tutorial_narrative_context = self._extract_tutorial_context(section_content)
        
        return DocumentationArtifact(
            name=name,
            type=entity_type,
            file_path=file_path,
            content=section_content,
            summary=summary,
            parameters=parameters,
            return_info=return_info,
            exceptions_documented=exceptions_documented,
            examples=examples,
            has_summary=has_summary,
            has_parameter_descriptions=has_parameter_descriptions,
            has_return_description=has_return_description,
            has_exception_descriptions=has_exception_descriptions,
            has_usage_examples=has_usage_examples,
            tutorial_narrative_context=tutorial_narrative_context,
            metadata={'start_position': start_pos}
        )
    
    def _extract_comprehensive_section(self, content: str, start_pos: int) -> str:
        """Extract complete section content until next heading."""
        lines = content[start_pos:].split('\n')
        section_lines = []
        
        # Take content until next same-level or higher heading
        first_line = lines[0] if lines else ""
        heading_level = len(re.match(r'^(#+)', first_line).group(1)) if re.match(r'^#+', first_line) else 6
        
        for i, line in enumerate(lines):
            if i > 0 and re.match(r'^#+\s+', line):
                current_level = len(re.match(r'^(#+)', line).group(1))
                if current_level <= heading_level:
                    break
            section_lines.append(line)
        
        return '\n'.join(section_lines).strip()
    
    def _extract_summary(self, content: str) -> Optional[str]:
        """Extract summary/description section."""
        lines = content.split('\n')
        summary_lines = []
        
        # Look for first paragraph after heading
        in_summary = False
        for line in lines[1:]:  # Skip heading line
            line = line.strip()
            if not line:
                if in_summary:
                    break
                continue
            if re.match(r'^#{2,6}\s+', line) or line.startswith('**'):
                break
            if not in_summary:
                in_summary = True
            summary_lines.append(line)
        
        return '\n'.join(summary_lines).strip() if summary_lines else None
    
    def _extract_documented_parameters(self, content: str) -> List[Dict[str, Any]]:
        """Extract parameter documentation."""
        parameters = []
        
        # Look for parameter sections
        param_patterns = [
            r'(?i)(?:parameters?|args?|arguments?):\s*\n(.*?)(?=\n\n|\n[#*]|\Z)',
            r'(?i)(?:param|parameter)\s+(\w+):\s*(.+?)(?=\n|$)',
        ]
        
        for pattern in param_patterns:
            matches = re.findall(pattern, content, re.DOTALL | re.MULTILINE)
            for match in matches:
                if isinstance(match, tuple) and len(match) == 2:
                    parameters.append({'name': match[0], 'description': match[1].strip()})
                elif isinstance(match, str):
                    # Parse parameter list
                    for line in match.split('\n'):
                        line = line.strip()
                        if ':' in line:
                            param_match = re.match(r'[-*]?\s*(\w+):\s*(.+)', line)
                            if param_match:
                                parameters.append({
                                    'name': param_match.group(1),
                                    'description': param_match.group(2)
                                })
        
        return parameters
    
    def _extract_return_documentation(self, content: str) -> Optional[str]:
        """Extract return value documentation."""
        return_patterns = [
            r'(?i)(?:returns?|return value):\s*(.+?)(?=\n\n|\n[#*]|\Z)',
            r'(?i)@return\s+(.+?)(?=\n|$)',
        ]
        
        for pattern in return_patterns:
            match = re.search(pattern, content, re.DOTALL)
            if match:
                return match.group(1).strip()
        
        return None
    
    def _extract_documented_exceptions(self, content: str) -> List[str]:
        """Extract documented exceptions."""
        exceptions = []
        
        exception_patterns = [
            r'(?i)(?:raises?|throws?|exceptions?):\s*\n(.*?)(?=\n\n|\n[#*]|\Z)',
            r'(?i)(?:raise|throw)\s+(\w+Exception)',
        ]
        
        for pattern in exception_patterns:
            matches = re.findall(pattern, content, re.DOTALL)
            for match in matches:
                if isinstance(match, str):
                    # Extract exception names from text
                    exception_names = re.findall(r'(\w+Exception|\w+Error)', match)
                    exceptions.extend(exception_names)
        
        return list(set(exceptions))  # Remove duplicates
    
    def _extract_usage_examples(self, content: str) -> List[str]:
        """Extract usage examples and code blocks."""
        examples = []
        
        # Extract code blocks
        code_block_pattern = r'```(?:\w+)?\n(.*?)\n```'
        code_blocks = re.findall(code_block_pattern, content, re.DOTALL)
        examples.extend(code_blocks)
        
        # Extract inline code examples
        inline_code_pattern = r'`([^`]+)`'
        inline_examples = re.findall(inline_code_pattern, content)
        examples.extend([ex for ex in inline_examples if len(ex) > 10])  # Only meaningful examples
        
        return examples
    
    def _extract_tutorial_context(self, content: str) -> Optional[str]:
        """Extract tutorial narrative context."""
        # Look for educational/explanatory content
        tutorial_indicators = [
            r'(?i)(this (?:tutorial|guide|example) (?:shows|demonstrates|explains).*?)(?=\n\n|\n[#*]|\Z)',
            r'(?i)(in this section.*?)(?=\n\n|\n[#*]|\Z)',
            r'(?i)(let\'s (?:see|look|examine).*?)(?=\n\n|\n[#*]|\Z)',
        ]
        
        for pattern in tutorial_indicators:
            match = re.search(pattern, content, re.DOTALL)
            if match:
                return match.group(1).strip()
        
        return None
