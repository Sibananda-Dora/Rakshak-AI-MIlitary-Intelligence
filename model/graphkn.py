import os
import json
import glob
from typing import Optional, Dict, Any, List
from dotenv import load_dotenv
from langchain_core.documents import Document
from langchain_experimental.graph_transformers import LLMGraphTransformer
from langchain_community.graphs import Neo4jGraph
from langchain_groq import ChatGroq

load_dotenv()

# -----------------------------------------------------------
# CONFIGURATION
# -----------------------------------------------------------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
RESULT_DIR = os.path.join(DATA_DIR, "result")

# -----------------------------------------------------------
# INITIALIZE CONNECTIONS
# -----------------------------------------------------------
def initialize():
    """Initialize Neo4j and LLM connections"""
    try:
        # Initialize Groq LLM
        llm = ChatGroq(
            model="llama-3.3-70b-versatile",
            api_key=os.getenv("GROQ_API_KEY"),
            temperature=0
        )
        
        # Initialize Neo4j Graph
        graph = Neo4jGraph(
            url=os.getenv("NEO4J_URI"),
            username=os.getenv("NEO4J_USERNAME"),
            password=os.getenv("NEO4J_PASSWORD")
        )
        
        print("Connected to Neo4j + Groq LLM")
        return graph, llm
    except Exception as e:
        print(f" ERROR CONNECTING: {e}")
        return None, None

# -----------------------------------------------------------
# HELPER FUNCTIONS
# -----------------------------------------------------------
def json_to_text(data: dict, filename: str) -> str:
    """Convert JSON data to readable text format"""
    text_parts = [f"Source File: {filename}"]
    
    # Extract key information
    if data.get("file_name"):
        text_parts.append(f"File: {data['file_name']}")
    
    if data.get("file_type"):
        text_parts.append(f"Type: {data['file_type']}")
    
    if data.get("timestamp"):
        text_parts.append(f"Timestamp: {data['timestamp']}")
    
    # File metadata
    if data.get("file_metadata"):
        meta = data["file_metadata"]
        text_parts.append(f"Location: {meta.get('place', 'Unknown')}")
        text_parts.append(f"Date: {meta.get('date', 'Unknown')}")
        text_parts.append(f"Time: {meta.get('time', 'Unknown')}")
    
    # Visual data
    if data.get("visual_data"):
        vis = data["visual_data"]
        if vis.get("object_detection"):
            text_parts.append(f"Detected Objects: {', '.join(vis['object_detection'])}")
        if vis.get("number_of_attackers"):
            text_parts.append(f"Number of Attackers: {vis['number_of_attackers']}")
        if vis.get("threat_posture"):
            text_parts.append(f"Threat Posture: {vis['threat_posture']}")
        if vis.get("is_manipulated"):
            text_parts.append(f" MANIPULATED CONTENT DETECTED")
    
    # Audio data
    if data.get("audio_data"):
        aud = data["audio_data"]
        if aud.get("gunshot_classification"):
            text_parts.append(f"Gunshot: {aud['gunshot_classification']}")
        if aud.get("screams_panic"):
            text_parts.append(f"Screams/Panic: {aud['screams_panic']}")
        if aud.get("is_synthetic"):
            text_parts.append(f" SYNTHETIC AUDIO DETECTED")
    
    # Text data
    if data.get("text_data"):
        txt = data["text_data"]
        if txt.get("entities"):
            text_parts.append(f"Entities: {txt['entities']}")
        if txt.get("locations"):
            text_parts.append(f"Locations: {txt['locations']}")
    
    # Summary
    if data.get("summary"):
        text_parts.append(f"Summary: {data['summary']}")
    
    return "\n".join(text_parts)

def find_all_json_files(directory: str) -> List[str]:
    """Recursively find all JSON files in directory"""
    json_files = []
    for root, dirs, files in os.walk(directory):
        for file in files:
            if file.endswith("_RESULT.json"):
                json_files.append(os.path.join(root, file))
    return json_files

# -----------------------------------------------------------
# MAIN INGESTION FUNCTION
# -----------------------------------------------------------
def ingest_to_knowledge_graph(clear_existing: bool = False):
    """
    Recursively scan result directory and push all JSON files to Neo4j knowledge graph
    
    Args:
        clear_existing: If True, clears existing graph before ingestion
    """
    print("\n" + "="*60)
    print("RAKSHAK KNOWLEDGE GRAPH BUILDER")
    print("="*60)
    
    # Initialize connections
    graph, llm = initialize()
    if not graph or not llm:
        print(" Failed to initialize. Check your .env configuration.")
        return
    
    # Find all JSON files
    print(f"\n Scanning directory: {RESULT_DIR}")
    json_files = find_all_json_files(RESULT_DIR)
    
    if not json_files:
        print("  No JSON result files found.")
        return
    
    print(f"Found {len(json_files)} JSON files")
    
    # Load and convert to documents
    docs = []
    skipped = 0
    
    for filepath in json_files:
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            # Skip fake/manipulated content (optional)
            is_fake = False
            if data.get("visual_data") and data["visual_data"].get("is_manipulated"):
                is_fake = True
            if data.get("audio_data") and data["audio_data"].get("is_synthetic"):
                is_fake = True
            
            if is_fake:
                print(f"     Skipping fake content: {os.path.basename(filepath)}")
                skipped += 1
                continue
            
            # Convert to document
            text_content = json_to_text(data, os.path.basename(filepath))
            docs.append(Document(page_content=text_content))
            print(f"   ✓ Loaded: {os.path.basename(filepath)}")
            
        except Exception as e:
            print(f"   ✗ Error reading {os.path.basename(filepath)}: {e}")
    
    if not docs:
        print("\n  No valid documents to process.")
        return
    
    print(f"\n Processing {len(docs)} documents (skipped {skipped} fake files)")
    
    # Clear existing graph if requested
    if clear_existing:
        print("\n  Clearing existing graph...")
        graph.query("MATCH (n) DETACH DELETE n")
        print("   ✓ Graph cleared")
    
    # Define schema
    print("\n Configuring graph schema...")
    allowed_nodes = [
        "Event", "Person", "Location", "Weapon", "Vehicle",
        "SuspiciousActivity", "Risk", "Evidence", "PatrolTeam",
        "TimeWindow", "File", "Object", "ForceType", "Entity"
    ]
    
    allowed_rels = [
        "OCCURRED_AT", "INVOLVES_PERSON", "INVOLVES_WEAPON",
        "HAS_RISK", "HAS_EVIDENCE", "OBSERVED_NEAR",
        "USES_VEHICLE", "LINKED_TO", "NEXT_EVENT",
        "RECORDED_AT", "VISUALLY_DETECTED", "AUDIO_DETECTED",
        "MENTIONS", "IDENTIFIED_AS"
    ]
    
    # Create transformer
    transformer = LLMGraphTransformer(
        llm=llm,
        allowed_nodes=allowed_nodes,
        allowed_relationships=allowed_rels,
        node_properties=True,
        relationship_properties=True,
        strict_mode=False
    )
    
    # Transform documents to graph
    print("\n Transforming documents to graph structure...")
    try:
        graph_docs = transformer.convert_to_graph_documents(docs)
        print(f"   ✓ Generated {len(graph_docs)} graph documents")
    except Exception as e:
        print(f"   ✗ Transformation error: {e}")
        return
    
    # Add to Neo4j
    print("\n Pushing to Neo4j...")
    try:
        graph.add_graph_documents(graph_docs, include_source=True)
        print("   ✓ Successfully added to knowledge graph")
    except Exception as e:
        print(f"   ✗ Neo4j error: {e}")
        return
    
    # Refresh schema
    graph.refresh_schema()
    
    # Summary
    print("\n" + "="*60)
    print(" KNOWLEDGE GRAPH BUILD COMPLETE")
    print("="*60)
    print(f"   Files Processed: {len(docs)}")
    print(f"   Files Skipped: {skipped}")
    print(f"   Graph Documents: {len(graph_docs)}")
    print(f"\n   Access Neo4j Browser: http://localhost:7474")
    print("="*60 + "\n")

# -----------------------------------------------------------
# MAIN EXECUTION
# -----------------------------------------------------------
if __name__ == "__main__":
    import sys
    
    # Check for clear flag
    clear_graph = "--clear" in sys.argv or "-c" in sys.argv
    
    if clear_graph:
        print("\n WARNING: This will clear the existing knowledge graph!")
        response = input("Continue? (yes/no): ")
        if response.lower() != "yes":
            print("Aborted.")
            sys.exit(0)
    
    ingest_to_knowledge_graph(clear_existing=clear_graph)
