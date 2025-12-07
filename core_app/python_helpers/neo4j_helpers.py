import json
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
    
def get_all_audits():
    cypher = """
    MATCH (a:Audit)
    RETURN a.id AS id, a.name AS name, a.uploader AS uploader, a.uploaded_at AS uploaded_at
    ORDER BY a.uploaded_at DESC
    """
    with _driver.session(database=settings.NEO4J_DB) as session:
        result = session.run(cypher)
        return [r.data() for r in result]

    
def create_audit_cypher(name, uploader, measure_ids):
    def q(s): return s.replace("\\", "\\\\").replace("'", "\\'")
    def pref(mid): return mid if str(mid).startswith("MEASURE:") else f"MEASURE:{mid}"
    items = [f"{{mid:'{q(pref(mid))}'}}" for mid in measure_ids]
    items_literal = "[\n  " + ",\n  ".join(items) + "\n]"

    cypher = f"""WITH {items_literal} AS items,
     '{q(name)}' AS _name,
     '{q(uploader)}' AS _uploader
                    MERGE (a:Audit {{
                    id: toLower(replace(_uploader,' ','-')) + '-' + toString(datetime().epochMillis)
                    }})
                    ON CREATE SET
                    a.name = _name,
                    a.uploader = _uploader,
                    a.uploaded_at = datetime()
                    WITH a, items
                    UNWIND items AS it
                    MATCH (m:Measure {{id: it.mid}})
                    MERGE (a)-[:CHECKS]->(m);"""
    return cypher

def run_cypher(cypher_code):
    with _driver.session(database=settings.NEO4J_DB) as session:
        session.run(cypher_code)

def load_audit_measures(audit_id):
    measures = []

    with _driver.session(database=settings.NEO4J_DB) as session:
        result = session.run(
            """
            MATCH (m:Measure)
            OPTIONAL MATCH (a:Audit {id: $audit_id})-[:CHECKS]->(m)
            RETURN m.id AS id,
                   m.tipus AS tipus,
                   m.eir AS eir,
                   CASE WHEN a IS NULL THEN "NM" ELSE "M" END AS ad
            """,
            audit_id=audit_id
        )

        for row in result:
            measures.append({
                "id": row["id"],
                "type": row["tipus"],# Biztosító / Támogató
                "eir": row["eir"],# SZ vagy EIR
                "ad": row["ad"]# M vagy NM
            })

    return measures

def get_audit_by_id(audit_id):
    record = None
    with _driver.session(database=settings.NEO4J_DB) as session:
        query = f"""
                MATCH (a:Audit {{id: '{audit_id}'}})
                OPTIONAL MATCH (a)-[:CHECKS]->(m:Measure)<-[:HAS_MEASURE]-(c:Category)
                RETURN a, collect(m) AS measures, collect(c.name) AS categories
            """
        result = session.run(query)
        record = result.single()
    return record

def update_audit_vmi(audit_id, vmi_data):
    """
    vmi_data = {
        "vmi": float,
        "avg_biztosito": float,
        "avg_tamogato": float,
        "count_biztosito": int,
        "count_tamogato": int
    }
    """
    record = None
    with _driver.session(database=settings.NEO4J_DB) as session:
        query = f"""
        MATCH (a:Audit {{id: '{audit_id}'}})
        SET a.vmi = {vmi_data['vmi']},
            a.avg_biztosito = {vmi_data['avg_biztosito']},
            a.avg_tamogato = {vmi_data['avg_tamogato']},
            a.count_biztosito = {vmi_data['count_biztosito']},
            a.count_tamogato = {vmi_data['count_tamogato']},
            a.status = 'checked'
        RETURN a
        """
        record = session.run(query).single()
    return record 

def generate_offers(audit_id):
    with _driver.session(database=settings.NEO4J_DB) as session:
        cypher = """
        // 1. Get all measures the audit already checked
        MATCH (a:Audit {id: $audit_id})-[:CHECKS]->(checked:Measure)
        WITH collect(checked) AS checked_measures

        // 2. Candidate measures = within 2 hops of any checked measure
        UNWIND checked_measures AS cm
        MATCH (cm)-[*1..2]-(cand:Measure)
        WHERE NOT cand IN checked_measures
        WITH DISTINCT cand AS m, checked_measures

        // 3. Compute ladder depth = shortest path to any checked measure
        OPTIONAL MATCH shortest = shortestPath((m)-[*1..5]->(ca:Measure))
        WHERE ca IN checked_measures
        WITH m, checked_measures, 
             CASE WHEN shortest IS NULL THEN null ELSE length(shortest) END AS ladder_depth

        // 4. Dependencies (only immediate parents)
        OPTIONAL MATCH (m)-[:DEPENDS_ON]->(parent:Measure)
        WITH m, checked_measures, ladder_depth,
             collect(parent) AS parents

        RETURN 
            m.name AS name,
            [p IN parents WHERE p IN checked_measures | p.name] AS checked_dependencies,
            [p IN parents WHERE NOT p IN checked_measures | p.name] AS missing_dependencies,
            ladder_depth
        ORDER BY 
            ladder_depth ASC, 
            size([p IN parents WHERE NOT p IN checked_measures | p]) ASC
        LIMIT 10
        """
        print(cypher)
        result = session.run(cypher, {"audit_id": audit_id})
        offers = [record.data() for record in result]

    return offers