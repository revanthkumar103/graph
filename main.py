from neo4j import GraphDatabase
from loguru import logger
from typing import List, Dict, Any, Optional
from ..models.schemas import Entity, Relation, Triple
from ..utils.config import settings

class Neo4jGraphStore:
    """Graph persistence layer using Neo4j and Cypher queries."""
    
    def __init__(self, uri: str = None, username: str = None, password: str = None):
        uri = uri or settings.NEO4J_URI
        username = username or settings.NEO4J_USERNAME
        password = password or settings.NEO4J_PASSWORD
        
        try:
            self.driver = GraphDatabase.driver(uri, auth=(username, password))
            self.driver.verify_connectivity()
            logger.info("Connected to Neo4j database.")
        except Exception as e:
            logger.error(f"Failed to connect to Neo4j: {e}")
            raise

    def close(self):
        self.driver.close()

    def initialize_schema(self):
        """Initialize Neo4j with a schema (constraints, indexes)."""
        queries = [
            "CREATE CONSTRAINT entity_id IF NOT EXISTS FOR (e:Entity) REQUIRE e.id IS UNIQUE",
            "CREATE CONSTRAINT entity_name IF NOT EXISTS FOR (e:Entity) REQUIRE e.name IS UNIQUE",
            "CREATE INDEX entity_name_idx IF NOT EXISTS FOR (e:Entity) ON (e.name)",
            "CREATE INDEX entity_type_idx IF NOT EXISTS FOR (e:Entity) ON (e.type)"
        ]
        with self.driver.session() as session:
            for q in queries:
                try:
                    session.run(q)
                except Exception as e:
                    logger.warning(f"Failed to run schema query: {e}")

    def upsert_triple(self, triple: Triple):
        """Atomically upsert entities and relationship."""
        query = """
        MERGE (a:Entity {name: $src_name})
        ON CREATE SET a.type = $src_type, a.source_doc_id = $doc_id, a.id = $src_id
        
        MERGE (b:Entity {name: $tgt_name})
        ON CREATE SET b.type = $tgt_type, b.source_doc_id = $doc_id, b.id = $tgt_id
        
        WITH a, b
        CALL apoc.create.relationship(a, $rel_type, {
            confidence: $confidence, 
            source_doc_id: $doc_id
        }, b) YIELD rel
        RETURN rel
        """
        # Note: apoc.create.relationship is used to allow dynamic relation types safely.
        # Ensure APOC is installed on Neo4j. If not, fallback to a defined set of types.
        
        # Fallback version if APOC is not available:
        fallback_query = """
        MERGE (a:Entity {name: $src_name})
        ON CREATE SET a.type = $src_type, a.source_doc_id = $doc_id
        MERGE (b:Entity {name: $tgt_name})
        ON CREATE SET b.type = $tgt_type, b.source_doc_id = $doc_id
        MERGE (a)-[r:REL {type: $rel_type}]->(b)
        SET r.confidence = $confidence, r.source_doc_id = $doc_id
        """
        
        # To avoid complex APOC setup in local dev, let's use a generic relationship with property:
        safe_query = """
        MERGE (a:Entity {name: $src_name})
        ON CREATE SET a.type = $src_type, a.source_doc_id = $doc_id
        MERGE (b:Entity {name: $tgt_name})
        ON CREATE SET b.type = $tgt_type, b.source_doc_id = $doc_id
        MERGE (a)-[r:RELATES_TO {type: $rel_type}]->(b)
        ON CREATE SET r.confidence = $confidence, r.source_doc_id = $doc_id
        """

        with self.driver.session() as session:
            session.run(safe_query, 
                src_name=triple.subject_entity.name,
                src_type=triple.subject_entity.type,
                src_id=triple.subject_entity.id or triple.subject_entity.name,
                tgt_name=triple.object_entity.name,
                tgt_type=triple.object_entity.type,
                tgt_id=triple.object_entity.id or triple.object_entity.name,
                rel_type=triple.relation.relation_type,
                confidence=triple.relation.confidence,
                doc_id=triple.relation.source_doc_id
            )

    def get_entity_neighborhood(self, entity_id: str, depth: int = 1) -> Dict[str, Any]:
        """Fetch an entity and its N-hop neighbors for visualization."""
        query = f"""
        MATCH (e:Entity {{name: $entity_id}})
        CALL apoc.path.subgraphAll(e, {{maxLevel: $depth}})
        YIELD nodes, relationships
        RETURN [n in nodes | {{id: n.name, type: n.type, properties: properties(n)}}] as nodes,
               [r in relationships | {{source: startNode(r).name, target: endNode(r).name, type: r.type, properties: properties(r)}}] as edges
        """
        # Simplest variant without APOC
        minimal_query = """
        MATCH (s:Entity {name: $entity_id})-[r]-(t:Entity)
        RETURN s, r, t
        """
        
        with self.driver.session() as session:
            result = session.run(minimal_query, entity_id=entity_id)
            nodes = []
            edges = []
            seen_nodes = set()
            
            for record in result:
                s = record['s']
                t = record['t']
                r = record['r']
                
                for node in [s, t]:
                    if node['name'] not in seen_nodes:
                        nodes.append({"id": node['name'], "type": node.get('type', 'Unknown')})
                        seen_nodes.add(node['name'])
                
                edges.append({
                    "source": s['name'],
                    "target": t['name'],
                    "type": r['type'] if 'type' in r else r.type # Depends on Neo4j driver version
                })
            
            return {"nodes": nodes, "links": edges}

    def get_stats(self) -> Dict[str, Any]:
        """Get graph statistics (node count, edge count, hubs)."""
        with self.driver.session() as session:
            node_count = session.run("MATCH (n) RETURN count(n) as count").single()['count']
            edge_count = session.run("MATCH ()-[r]->() RETURN count(r) as count").single()['count']
            
            # Hubs (top most connected nodes)
            hubs_result = session.run("""
            MATCH (n:Entity)
            RETURN n.name as name, n.type as type, count{(n)--()} as degree
            ORDER BY degree DESC LIMIT 10
            """)
            hubs = [dict(row) for row in hubs_result]
            
            return {
                "node_count": node_count,
                "edge_count": edge_count,
                "top_hubs": hubs
            }
