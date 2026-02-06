import os
import json
from dotenv import load_dotenv
from langchain_community.graphs import Neo4jGraph

load_dotenv()

# --- CONFIGURATION ---
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
RESULT_DIR = os.path.join(DATA_DIR, "result") 

# --- NEO4J CONNECTION ---
url = os.getenv("NEO4J_URI")
username = os.getenv("NEO4J_USERNAME")
password = os.getenv("NEO4J_PASSWORD")

if not url:
    print("Error: Neo4j credentials not found in .env")
    exit(1)

graph = Neo4jGraph(url=url, username=username, password=password)

def clear_database():
    """Wipes the DB clean (Optional - good for dev)"""
    print("   Clearing existing Neo4j data...")
    graph.query("MATCH (n) DETACH DELETE n")

def ingest_raw_results():
    print(f"    Starting Raw Graph Ingestion from {RESULT_DIR}...")
    
    file_count = 0
    skipped_count = 0
    
    for root, dirs, files in os.walk(RESULT_DIR):
        for file in files:
            if file.endswith("_RESULT.json"):
                file_path = os.path.join(root, file)
                try:
                    with open(file_path, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                        
                        # --- 1. FILTER OUT FAKES ---
                        visual_data = data.get('visual_data') or {}
                        audio_data = data.get('audio_data') or {}
                        is_fake_vis = visual_data.get('is_manipulated', False)
                        is_fake_aud = audio_data.get('is_synthetic', False)
                        
                        if is_fake_vis or is_fake_aud:
                            print(f"   ⚠️ Skipping Fake File: {file}")
                            skipped_count += 1
                            continue

                        process_file_data(data)
                        file_count += 1
                except Exception as e:
                    print(f"   Error processing {file}: {e}")

    print(f"  Ingestion Complete. Processed {file_count} files. Skipped {skipped_count} fakes.")

def process_file_data(data):
    file_name = data.get('file_name')
    file_type = data.get('file_type')
    timestamp = data.get('timestamp')
    summary = data.get('summary', 'No summary')
    
    # 2. MERGE FILE NODE
    graph.query("""
    MERGE (f:File {name: $name})
    SET f.type = $type, 
        f.timestamp = $time,
        f.summary = $summary
    """, {
        "name": file_name,
        "type": file_type,
        "time": timestamp,
        "summary": summary
    })

    # 3. LINK LOCATION
    meta = data.get('file_metadata', {})
    place = meta.get('place')
    if place and place != "Unknown":
        graph.query("""
        MERGE (l:Location {name: $place})
        WITH l
        MATCH (f:File {name: $name})
        MERGE (f)-[:RECORDED_AT]->(l)
        """, {"place": place, "name": file_name})

    # 4. VISUAL DATA (With Force Identity)
    vis = data.get('visual_data')
    if vis:
        posture = vis.get('threat_posture')
        
        # Capture Force Identity (e.g. "Irregular Hostile")
        force_type = vis.get('force_identification', 'Unknown')

        graph.query("""
        MATCH (f:File {name: $name})
        SET f.threat_posture = $posture,
            f.force_identification = $force_id
        """, {"name": file_name, "posture": posture, "force_id": force_type})
        
        # Link Force Type as a Node (Powerful for queries like "Show all Irregular Forces")
        if force_type != "Unknown":
            graph.query("""
            MERGE (ft:ForceType {name: $force_id})
            WITH ft
            MATCH (f:File {name: $name})
            MERGE (f)-[:IDENTIFIED_AS]->(ft)
            """, {"force_id": force_type, "name": file_name})

        # Objects
        objects = vis.get('object_detection', [])
        for obj in objects:
            clean_obj = obj.split(" ")[-1] if " " in obj else obj 
            clean_obj = clean_obj.replace("(s)", "").strip()
            
            graph.query("""
            MERGE (o:Object {name: $obj})
            WITH o
            MATCH (f:File {name: $name})
            MERGE (f)-[:VISUALLY_DETECTED]->(o)
            """, {"obj": clean_obj, "name": file_name})

    # 5. AUDIO DATA
    aud = data.get('audio_data')
    if aud:
        if aud.get('gunshot_classification') == "Detected":
            graph.query("""
            MERGE (e:Event {name: 'Gunshot'})
            SET e.type = 'Kinetic'
            WITH e
            MATCH (f:File {name: $name})
            MERGE (f)-[:AUDIO_DETECTED]->(e)
            """, {"name": file_name})
            
        if aud.get('screams_panic'):
            graph.query("""
            MERGE (e:Event {name: 'Screams'})
            SET e.type = 'Distress'
            WITH e
            MATCH (f:File {name: $name})
            MERGE (f)-[:AUDIO_DETECTED]->(e)
            """, {"name": file_name})

    # 6. TEXT DATA
    txt = data.get('text_data')
    if txt:
        entities = txt.get('entities', [])
        if isinstance(entities, list):
            for ent in entities:
                # Handle Dicts from Llama (if any slipped through)
                if isinstance(ent, dict):
                    ent_name = ent.get('name', str(ent))
                else:
                    ent_name = str(ent)

                graph.query("""
                MERGE (e:Entity {name: $ent})
                WITH e
                MATCH (f:File {name: $name})
                MERGE (f)-[:MENTIONS]->(e)
                """, {"ent": ent_name, "name": file_name})

def main():
    ingest_raw_results()

if __name__ == "__main__":
    main()