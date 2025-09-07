"""Git utilities for repository operations."""

import subprocess
import logging
from pathlib import Path


class GitUtils:
    """Utilities for Git repository operations."""
    
    @staticmethod
    def clone_repository(repo_url: str, target_dir: str) -> None:
        """Clone a Git repository to the target directory."""
        logger = logging.getLogger(__name__)
        
        try:
            result = subprocess.run(
                ['git', 'clone', repo_url, target_dir],
                check=True,
                capture_output=True,
                text=True
            )
            logger.info(f"Successfully cloned repository: {repo_url}")
        except subprocess.CalledProcessError as e:
            logger.error(f"Failed to clone repository: {e.stderr}")
            raise
    
    @staticmethod
    def is_git_repository(directory: str) -> bool:
        """Check if directory is a Git repository."""
        git_dir = Path(directory) / '.git'
        return git_dir.exists()
