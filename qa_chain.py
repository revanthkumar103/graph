import pandas as pd
from sqlalchemy import create_engine, MetaData, Table, select
from loguru import logger
from typing import List, Dict, Any, Optional
import PyPDF2
from docx import Document
import io

class SQLConnector:
    """Connector to pull data from SQL databases via SQLAlchemy."""
    
    def __init__(self, connection_string: str):
        self.engine = create_engine(connection_string)
        self.metadata = MetaData()

    def fetch_table_data(self, table_name: str, batch_size: int = 1000) -> List[Dict[str, Any]]:
        """Fetch all rows from a table as a list of dicts."""
        try:
            with self.engine.connect() as conn:
                table = Table(table_name, self.metadata, autoload_with=self.engine)
                query = select(table)
                # For simplicity, returning all. For production, use batching.
                result = conn.execute(query)
                # Convert results to dictionaries
                rows = [dict(row._mapping) for row in result.fetchall()]
                logger.info(f"Fetched {len(rows)} rows from table {table_name}.")
                return rows
        except Exception as e:
            logger.error(f"Failed to fetch data from {table_name}: {e}")
            raise

class FileProcessor:
    """Helper to extract text from various file formats."""
    
    @staticmethod
    def extract_text(file_content: bytes, file_type: str) -> str:
        """Extracts text from PDF, DOCX, TXT, CSV based on type."""
        if file_type.lower() == 'pdf':
            pdf_reader = PyPDF2.PdfReader(io.BytesIO(file_content))
            return "\n".join([page.extract_text() for page in pdf_reader.pages])
            
        elif file_type.lower() == 'docx':
            doc = Document(io.BytesIO(file_content))
            return "\n".join([p.text for p in doc.paragraphs])
            
        elif file_type.lower() == 'txt':
            return file_content.decode('utf-8', errors='ignore')
            
        elif file_type.lower() == 'csv':
            df = pd.read_csv(io.BytesIO(file_content))
            # Convert rows to descriptive text chunks for better extraction
            return df.to_json(orient='records')
            
        else:
            raise ValueError(f"Unsupported file type: {file_type}")
