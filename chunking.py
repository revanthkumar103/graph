import spacy
from langchain_openai import ChatOpenAI
from langchain.prompts import ChatPromptTemplate
from typing import List, Dict, Any, Tuple
from loguru import logger
import json
from ..models.schemas import Entity, Relation, Triple, DocumentChunk
from ..ingestion.document_cleaner import DocumentCleaner
from ..utils.config import settings

class ExtractionPipeline:
    """Extraction Engine to identify entities and relationships using LLM + NLP."""
    
    def __init__(self, spacy_model: str = "en_core_web_trf"):
        logger.info(f"Loading SpaCy model: {spacy_model}...")
        try:
            self.nlp = spacy.load(spacy_model)
        except OSError:
            logger.warning(f"SpaCy model {spacy_model} not found, installing...")
            spacy.cli.download(spacy_model)
            self.nlp = spacy.load(spacy_model)
        
        self.llm = ChatOpenAI(
            model=settings.LLM_MODEL, 
            temperature=0, 
            openai_api_key=settings.OPENROUTER_API_KEY,
            openai_api_base=settings.OPENROUTER_BASE_URL,
            # OpenRouter specific headers can be added if needed via default_headers
            default_headers={
                "HTTP-Referer": "https://enterprise-kg.builder", # Documentation recommended
                "X-Title": "Enterprise KG Builder"
            }
        )
        
        self.prompt = ChatPromptTemplate.from_messages([
            ("system", """You are an expert knowledge graph extractor for enterprise data. 
            Identify all named entities and extract the precise relationships between them from the provided text chunk.
            
            Entities labels: PERSON, ORG, LOCATION, CONCEPT, EVENT, PRODUCT.
            Relationships should be concise (e.g., 'WORKS_FOR', 'ACQUIRED_BY', 'LOCATED_IN', 'INVENTED').
            
            Format your response strictly as a JSON object:
            {{
              "entities": [{"name": "entity_name", "type": "label"}],
              "relationships": [{"subject": "entity_1", "relation": "EXTRACTED_TYPE", "object": "entity_2"}]
            }}"""),
            ("user", "Text Chunk: {text}")
        ])

    def pre_filter_entities(self, text: str) -> List[str]:
        """Use SpaCy as a cheap pre-filter to find potential named entities."""
        doc = self.nlp(text)
        return [ent.text for ent in doc.ents]

    async def extract_triples(self, chunk: DocumentChunk) -> List[Triple]:
        """Run the GPT-4 extraction on a document chunk."""
        # Clean text
        text = DocumentCleaner.clean_text(chunk.content)
        
        # Pre-filter check: skip if no named entities found by SpaCy (optional optimization)
        potential_entities = self.pre_filter_entities(text)
        if not potential_entities:
            logger.debug(f"Skipping chunk {chunk.id} - no SpaCy entities found.")
            # Still proceed to LLM for non-standard entities but this is an optional skip point.
        
        try:
            # LLM Call
            messages = self.prompt.format_messages(text=text)
            response = await self.llm.ainvoke(messages)
            
            # Content parsing
            data = json.loads(response.content)
            
            # Map JSON to Pydantic objects
            triples = []
            entities_map = {e['name'].lower(): Entity(
                name=e['name'], 
                type=e['type'], 
                source_doc_id=chunk.doc_id
            ) for e in data.get('entities', [])}
            
            for rel in data.get('relationships', []):
                subject_name = rel['subject']
                object_name = rel['object']
                
                subject_entity = entities_map.get(subject_name.lower())
                object_entity = entities_map.get(object_name.lower())
                
                if subject_entity and object_entity:
                    relation = Relation(
                        subject=subject_entity.name,
                        relation_type=rel['relation'],
                        object=object_entity.name,
                        source_doc_id=chunk.doc_id
                    )
                    triples.append(Triple(
                        subject_entity=subject_entity,
                        relation=relation,
                        object_entity=object_entity
                    ))
            
            logger.info(f"Extracted {len(triples)} triples from chunk {chunk.id}.")
            return triples
            
        except Exception as e:
            logger.error(f"Extraction failed for chunk {chunk.id}: {e}")
            return []
