from backend.graph.graph_store import Neo4jGraphStore
from backend.models.schemas import Entity, Relation, Triple
from loguru import logger

def seed_sample_data():
    """Seeds the graph with a small example to demonstrate the schema."""
    store = Neo4jGraphStore()
    
    # 0. Initialize schema
    store.initialize_schema()
    
    # 1. Define Entities
    microsoft = Entity(name="Microsoft", type="ORG")
    open_ai = Entity(name="OpenAI", type="ORG")
    satya_nadella = Entity(name="Satya Nadella", type="PERSON")
    sam_altman = Entity(name="Sam Altman", type="PERSON")
    redmond = Entity(name="Redmond", type="LOCATION")
    
    # 2. Define Triples
    triples = [
        Triple(
            subject_entity=microsoft,
            relation=Relation(subject="Microsoft", relation_type="PARTNERED_WITH", object="OpenAI"),
            object_entity=open_ai
        ),
        Triple(
            subject_entity=satya_nadella,
            relation=Relation(subject="Satya Nadella", relation_type="CEO_OF", object="Microsoft"),
            object_entity=microsoft
        ),
        Triple(
            subject_entity=sam_altman,
            relation=Relation(subject="Sam Altman", relation_type="CEO_OF", object="OpenAI"),
            object_entity=open_ai
        ),
        Triple(
            subject_entity=microsoft,
            relation=Relation(subject="Microsoft", relation_type="LOCATED_IN", object="Redmond"),
            object_entity=redmond
        )
    ]
    
    # 3. Insert
    for t in triples:
        try:
            store.upsert_triple(t)
            logger.success(f"Inserted: {t.relation.subject} -> {t.relation.relation_type} -> {t.relation.object}")
        except Exception as e:
            logger.error(f"Failed to insert triple: {e}")
            
    store.close()
    logger.info("Seeding complete.")

if __name__ == "__main__":
    seed_sample_data()
