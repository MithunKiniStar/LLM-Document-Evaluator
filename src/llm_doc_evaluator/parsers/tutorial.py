"""Tutorial documentation parser for analyzing narrative/educational documentation."""

from __future__ import annotations

import os
import re
import logging
from pathlib import Path
from typing import List, Dict, Any, Optional, Set

from ..core.models import TutorialSection, TutorialDocument


class TutorialDocumentationParser:
    """Parser for tutorial-style documentation."""
    
    def __init__(self):
        self.logger = logging.getLogger(self.__class__.__name__)
        self.supported_extensions = ['.md', '.markdown']
        
        # Patterns to identify microservices, technologies, and concepts
        self.service_patterns = [
            r'(\w+)-service',
            r'(api-gateway|config-server)',
            r'(user|product|order|cart|payment|notification)-service'
        ]
        
        self.technology_patterns = [
            r'\b(Spring Boot|Spring Security|JWT|Redis|MySQL|PostgreSQL|Docker|Kubernetes)\b',
            r'\b(REST|API|HTTP|JSON|OAuth|HTTPS|SSL|TLS)\b',
            r'\b(Maven|Gradle|Git|GitHub|Jenkins|CI/CD)\b',
            r'\b(Microservices|Eureka|Zuul|Feign|Hystrix)\b'
        ]
        
        self.concept_patterns = [
            r'\b(authentication|authorization|security|token|validation)\b',
            r'\b(configuration|centralized|distributed|load balancing)\b',
            r'\b(routing|gateway|proxy|filter|middleware)\b',
            r'\b(database|repository|entity|model|DTO|mapper)\b',
            r'\b(exception|error handling|logging|monitoring)\b',
            r'\b(cache|caching|session|state|stateless)\b'
        ]
    
    def parse_directory(self, directory: str) -> List[TutorialDocument]:
        """Parse all tutorial documentation files in a directory."""
        documents = []
        
        for root, dirs, files in os.walk(directory):
            # Skip hidden directories
            dirs[:] = [d for d in dirs if not d.startswith('.')]
            
            for file in files:
                if any(file.endswith(ext) for ext in self.supported_extensions):
                    file_path = os.path.join(root, file)
                    try:
                        document = self.parse_file(file_path)
                        if document:
                            documents.append(document)
                            self.logger.debug(f"Parsed tutorial document: {file_path}")
                    except Exception as e:
                        self.logger.warning(f"Failed to parse {file_path}: {e}")
        
        return documents
    
    def parse_file(self, file_path: str) -> Optional[TutorialDocument]:
        """Parse a single tutorial documentation file."""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # Extract basic document info
            title = self._extract_document_title(content, file_path)
            chapter_number = self._extract_chapter_number(title, file_path)
            
            # Parse sections
            sections = self._parse_sections(content, file_path)
            
            # Calculate statistics
            word_count = len(content.split())
            code_snippet_count = len(re.findall(r'```.*?```', content, re.DOTALL))
            
            # Aggregate concepts, services, and technologies
            all_concepts = set()
            all_services = set()
            all_technologies = set()
            
            for section in sections:
                all_concepts.update(section.concepts_mentioned)
                all_services.update(section.services_mentioned)
                all_technologies.update(section.technologies_mentioned)
            
            return TutorialDocument(
                title=title,
                file_path=file_path,
                sections=sections,
                chapter_number=chapter_number,
                total_word_count=word_count,
                code_snippet_count=code_snippet_count,
                concepts_covered=all_concepts,
                services_covered=all_services,
                technologies_covered=all_technologies
            )
            
        except Exception as e:
            self.logger.error(f"Error parsing tutorial file {file_path}: {e}")
            return None
    
    def _extract_document_title(self, content: str, file_path: str) -> str:
        """Extract the main title of the document."""
        lines = content.split('\n')
        
        # Look for the first H1 heading
        for line in lines:
            if line.startswith('# '):
                return line[2:].strip()
        
        # Fallback to filename
        return Path(file_path).stem.replace('_', ' ').title()
    
    def _extract_chapter_number(self, title: str, file_path: str) -> Optional[int]:
        """Extract chapter number if present."""
        # Try to extract from title
        chapter_match = re.search(r'Chapter\s+(\d+)', title, re.IGNORECASE)
        if chapter_match:
            return int(chapter_match.group(1))
        
        # Try to extract from filename
        filename = Path(file_path).name
        number_match = re.match(r'^(\d+)', filename)
        if number_match:
            return int(number_match.group(1))
        
        return None
    
    def _parse_sections(self, content: str, file_path: str) -> List[TutorialSection]:
        """Parse sections from the document content."""
        sections = []
        lines = content.split('\n')
        
        current_section = None
        current_content = []
        
        for line_num, line in enumerate(lines, 1):
            # Check for headers
            header_match = re.match(r'^(#{1,6})\s+(.+)$', line)
            
            if header_match:
                # Save previous section if exists
                if current_section:
                    current_section.content = '\n'.join(current_content).strip()
                    self._analyze_section_content(current_section)
                    sections.append(current_section)
                
                # Start new section
                level = len(header_match.group(1))
                title = header_match.group(2).strip()
                
                current_section = TutorialSection(
                    title=title,
                    level=level,
                    content="",
                    file_path=file_path,
                    line_number=line_num
                )
                current_content = []
            else:
                # Add content to current section
                if current_section:
                    current_content.append(line)
        
        # Don't forget the last section
        if current_section:
            current_section.content = '\n'.join(current_content).strip()
            self._analyze_section_content(current_section)
            sections.append(current_section)
        
        return sections
    
    def _analyze_section_content(self, section: TutorialSection) -> None:
        """Analyze section content to extract relevant information."""
        content = section.content.lower()
        
        # Extract code snippets
        code_snippets = re.findall(r'```.*?\n(.*?)```', section.content, re.DOTALL)
        section.code_snippets = [snippet.strip() for snippet in code_snippets]
        
        # Find mentioned services
        for pattern in self.service_patterns:
            matches = re.findall(pattern, content, re.IGNORECASE)
            section.services_mentioned.extend([match.lower() for match in matches if isinstance(match, str)])
            # Handle tuple results from groups
            for match in matches:
                if isinstance(match, tuple):
                    section.services_mentioned.extend([m.lower() for m in match if m])
        
        # Find mentioned technologies
        for pattern in self.technology_patterns:
            matches = re.findall(pattern, section.content, re.IGNORECASE)
            section.technologies_mentioned.extend(matches)
        
        # Find mentioned concepts
        for pattern in self.concept_patterns:
            matches = re.findall(pattern, content, re.IGNORECASE)
            section.concepts_mentioned.extend(matches)
        
        # Remove duplicates
        section.services_mentioned = list(set(section.services_mentioned))
        section.technologies_mentioned = list(set(section.technologies_mentioned))
        section.concepts_mentioned = list(set(section.concepts_mentioned))
