from django.conf import settings
from neo4j import GraphDatabase

# Create one driver per process
_driver = GraphDatabase.driver(settings.NEO4J_URI, auth=settings.NEO4J_AUTH)

def close_driver():
    try:
        _driver.close()
    except Exception:
        pass

def get_categories_with_measures():
    cypher = """
    MATCH (c:Category)-[:HAS_MEASURE]->(m:Measure)
    WITH c, m
    ORDER BY c.name, m.name
    RETURN c.name AS category,
           collect({id: coalesce(m.id, toString(id(m))), name: m.name}) AS measures
    ORDER BY category
    """
    with _driver.session(database=settings.NEO4J_DB) as session:
        result = session.run(cypher)
        return [r.data() for r in result]