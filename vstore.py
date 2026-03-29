import re
import html
from loguru import logger

class DocumentCleaner:
    """Utility to clean and normalize text extraction from documents."""
    
    @staticmethod
    def clean_text(text: str) -> str:
        """Cleans extracted text: strip HTML, fix encoding, remove boilerplate."""
        if not text:
            return ""
            
        # Unescape HTML entities
        text = html.unescape(text)
        
        # Strip remaining HTML tags
        text = re.sub(r'<[^>]+>', '', text)
        
        # Remove extra whitespace (including tabs, newlines, etc.)
        text = re.sub(r'\s+', ' ', text).strip()
        
        # Basic boilerplate removal (can be expanded)
        # 1. Page numbers
        text = re.sub(r'Page \d+ of \d+', '', text, flags=re.IGNORECASE)
        # 2. Confidentiality headers
        text = re.sub(r'CONFIDENTIAL|INTERNAL USE|DO NOT DISTRIBUTE', '', text, flags=re.IGNORECASE)
        
        # Normalize encoding - ensure it's utf-8
        try:
            text = text.encode('utf-8', 'ignore').decode('utf-8')
        except Exception as e:
            logger.warning(f"Failed to normalize encoding: {e}")
            
        return text

    @staticmethod
    def normalize_name(name: str) -> str:
        """Normalizes entity names for standard storage/matching."""
        # Remove titles and small words if necessary (e.g., 'Inc.', 'The', etc. for company matching)
        # For person names: remove titles like Dr., Mr., Mrs.
        name = re.sub(r'^(Dr\.|Mr\.|Mrs\.|Ms\.)\s+', '', name, flags=re.IGNORECASE)
        return name.strip()
