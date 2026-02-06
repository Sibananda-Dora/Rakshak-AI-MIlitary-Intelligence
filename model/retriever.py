import os
import json
import sys
from typing import Annotated, Literal, TypedDict, List
from dotenv import load_dotenv

# LangGraph & LangChain
from langgraph.graph import StateGraph, END
from langgraph.prebuilt import ToolNode, tools_condition
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph.message import add_messages

from langchain_core.messages import HumanMessage, SystemMessage, AIMessage, BaseMessage
from langchain_core.tools import tool
from langchain_chroma import Chroma
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_groq import ChatGroq
from langchain_community.graphs import Neo4jGraph

load_dotenv()

# --- CONFIGURATION ---
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
CHROMA_DB_DIR = os.path.join(DATA_DIR, "chroma_db")

if not os.getenv("GROQ_API_KEY"):
    os.environ["GROQ_API_KEY"] = os.getenv("GROQ_API_KEY1")

# Initialize LLM
llm = ChatGroq(model="llama-3.3-70b-versatile", temperature=0)

# Initialize Neo4j (Knowledge Graph)
try:
    neo4j_graph = Neo4jGraph(
        url=os.getenv("NEO4J_URI"),
        username=os.getenv("NEO4J_USERNAME"),
        password=os.getenv("NEO4J_PASSWORD")
    )
except:
    neo4j_graph = None

# -----------------------------------------------------------
# TOOLS DEFINITION
# -----------------------------------------------------------

@tool
def query_vector_db(query: str):
    """
    ACCESS THIS FOR: Unstructured Evidence & Specific Details.
    - Retrieving raw transcripts from audio.
    - Finding specific visual descriptions (e.g., "Was there a red car?").
    - Getting summaries of specific files.
    - Any question asking "What happened" or "Describe".
    """
    try:
        print(f"   [VectorDB] Searching evidence for: '{query}'...")
        
        # Fix SSL certificate issue
        import ssl
        ssl._create_default_https_context = ssl._create_unverified_context
        
        embeddings = HuggingFaceEmbeddings(model_name="all-MiniLM-L6-v2")
        vector_store = Chroma(
            persist_directory=CHROMA_DB_DIR,
            embedding_function=embeddings,
            collection_name="rakshak_intel_logs"
        )
        
        results = vector_store.similarity_search(query, k=5)
        
        if not results:
            return "No matching evidence found in vector database."
        
        context_parts = []
        for i, doc in enumerate(results, 1):
            source = doc.metadata.get('source', 'Unknown')
            location = doc.metadata.get('location', 'Unknown')
            doc_type = doc.metadata.get('type', 'Unknown')
            content = doc.page_content[:500]  # Limit content length
            
            context_parts.append(
                f"[{i}] SOURCE: {source} | TYPE: {doc_type} | LOCATION: {location}\n"
                f"    CONTENT: {content}\n"
            )
        
        return "\n".join(context_parts)
    except Exception as e:
        return f"Vector DB Error: {e}"

@tool
def query_knowledge_graph(query: str):
    """
    ACCESS THIS FOR: Structured Relationships & Strategic Intel.
    - Determining Threat Levels (Low/Medium/Critical).
    - Finding connections (e.g., "What events happened in Baisaran?").
    - Listing all detected weapons or entities across all files.
    - Any question asking "Where", "Who", "Risk Score", or "Correlations".
    """
    try:
        print(f"  [KnowledgeGraph] Querying structure for: '{query}'...")
        if not neo4j_graph:
            return "Knowledge Graph not connected. Rely on Vector DB."
        
        # Execute common intelligence queries
        query_lower = query.lower()
        
        # Query 1: List all weapons/objects detected
        if any(word in query_lower for word in ["weapon", "object", "detected", "gun", "rifle"]):
            cypher = """
            MATCH (f:File)-[:VISUALLY_DETECTED]->(o:Object)
            OPTIONAL MATCH (f)-[:RECORDED_AT]->(l:Location)
            RETURN f.name as file, o.name as object, f.type as file_type, 
                   l.name as location, f.threat_posture as threat
            ORDER BY f.timestamp DESC
            LIMIT 20
            """
            results = neo4j_graph.query(cypher)
            if results:
                output = "DETECTED WEAPONS/OBJECTS:\n"
                for r in results:
                    loc = r.get('location', 'Unknown')
                    threat = r.get('threat', 'Unknown')
                    output += f"- {r['object']} | Location: {loc} | Threat: {threat} | File: {r['file']}\n"
                return output
            return "No weapons detected in the knowledge graph."
        
        # Query 2: Location-based queries
        elif any(word in query_lower for word in ["location", "place", "where"]):
            cypher = """
            MATCH (f:File)-[:RECORDED_AT]->(l:Location)
            RETURN l.name as location, COUNT(f) as file_count, 
                   COLLECT(DISTINCT f.threat_posture) as threats
            ORDER BY file_count DESC
            """
            results = neo4j_graph.query(cypher)
            if results:
                output = "LOCATIONS MONITORED:\n"
                for r in results:
                    output += f"- {r['location']}: {r['file_count']} files, Threats: {r['threats']}\n"
                return output
            return "No location data found."
        
        # Query 3: Events (gunshots, screams)
        elif any(word in query_lower for word in ["event", "gunshot", "scream", "incident"]):
            cypher = """
            MATCH (f:File)-[:AUDIO_DETECTED]->(e:Event)
            RETURN e.name as event, e.type as event_type, 
                   COUNT(f) as occurrences, COLLECT(f.name) as files
            """
            results = neo4j_graph.query(cypher)
            if results:
                output = "DETECTED EVENTS:\n"
                for r in results:
                    output += f"- {r['event']} ({r['event_type']}): {r['occurrences']} occurrences\n"
                    output += f"  Files: {', '.join(r['files'][:3])}\n"
                return output
            return "No events detected."
        
        # Query 4: Force identification
        elif any(word in query_lower for word in ["force", "hostile", "threat", "attacker"]):
            cypher = """
            MATCH (f:File)-[:IDENTIFIED_AS]->(ft:ForceType)
            RETURN ft.name as force_type, COUNT(f) as count, 
                   COLLECT(f.name) as files
            """
            results = neo4j_graph.query(cypher)
            if results:
                output = "FORCE IDENTIFICATION:\n"
                for r in results:
                    output += f"- {r['force_type']}: {r['count']} files\n"
                return output
            return "No force identification data."
        
        # Default: Return schema overview
        else:
            neo4j_graph.refresh_schema()
            return f"Knowledge Graph Schema:\n{neo4j_graph.get_schema}"
            
    except Exception as e:
        return f"Graph Error: {e}"

@tool
def hybrid_search(query: str):
    """
    ACCESS THIS FOR: Comprehensive Intelligence Queries.
    - When you need both structured relationships AND detailed content.
    - Questions like "Tell me everything about X location"
    - Complex queries requiring multiple data sources.
    - When unsure which single tool to use.
    """
    try:
        print(f"   [HybridSearch] Querying both ChromaDB and Neo4j for: '{query}'...")
        
        # Query both sources
        vector_results = query_vector_db.invoke({"query": query})
        graph_results = query_knowledge_graph.invoke({"query": query})
        
        combined = f"=== VECTOR DATABASE RESULTS ===\n{vector_results}\n\n"
        combined += f"=== KNOWLEDGE GRAPH RESULTS ===\n{graph_results}"
        
        return combined
    except Exception as e:
        return f"Hybrid Search Error: {e}"

# Bind tools to LLM
tools = [query_vector_db, query_knowledge_graph, hybrid_search]
llm_with_tools = llm.bind_tools(tools)

# -----------------------------------------------------------
# AGENT GRAPH
# -----------------------------------------------------------

class AgentState(TypedDict):
    messages: Annotated[List[BaseMessage], add_messages]

def reasoner_node(state: AgentState):
    """
    The Brain: Decides which tool to use based on the System Prompt.
    """
    sys_msg = SystemMessage(content="""
    You are RAKSHAK, a Military Intelligence Router.
    
    RULES FOR TOOL SELECTION:
    1. **query_vector_db** - For specific details, transcripts, visual descriptions, "what happened" questions
    2. **query_knowledge_graph** - For locations, threat scores, connections, relationships, "where/who" questions
    3. **hybrid_search** - For comprehensive queries needing both structured and unstructured data
    
    IMPORTANT:
    - You MUST call at least one tool to answer every query
    - Choose the most appropriate tool based on the query type
    - After receiving tool results, provide a clear, actionable intelligence summary
    - Always cite sources from the tool output
    
    Base your response ONLY on actual tool output data.
    """)
    
    # Prepend system message to history if not present (simplified logic)
    messages = [sys_msg] + state["messages"]
    
    try:
        return {"messages": [llm_with_tools.invoke(messages)]}
    except Exception as e:
        # Fallback if tool call fails
        error_msg = AIMessage(content=f"Error processing request: {str(e)}")
        return {"messages": [error_msg]}

# Build the Graph
workflow = StateGraph(AgentState)

workflow.add_node("agent", reasoner_node)
workflow.add_node("tools", ToolNode(tools))

workflow.set_entry_point("agent")

# Logic: Agent -> (Decision) -> Tools -> Agent
workflow.add_conditional_edges(
    "agent",
    tools_condition, 
)
workflow.add_edge("tools", "agent")

# Enable Memory (Short-term conversation history)
memory = MemorySaver()
app = workflow.compile(checkpointer=memory)

# -----------------------------------------------------------
#  AUTONOMOUS QUERY FUNCTION
# -----------------------------------------------------------

def autonomous_query(query: str, thread_id: str = "auto_session"):
    """
    Autonomous query execution - LLM decides which tools to use once and returns results.
    No human interaction required.
    """
    config = {"configurable": {"thread_id": thread_id}}
    
    print(f"\n[RAKSHAK] Processing Query: '{query}'")
    print("-" * 60)
    
    try:
        # Execute the query through the agent
        events = app.stream(
            {"messages": [HumanMessage(content=query)]},
            config=config,
            stream_mode="values"
        )
        
        # Collect the final response
        final_response = None
        for event in events:
            if "messages" in event:
                msg = event["messages"][-1]
                # Get the final AI response (not intermediate tool calls)
                if isinstance(msg, AIMessage) and not msg.tool_calls:
                    final_response = msg.content
        
        print(f"\n[RESPONSE]\n{final_response}\n")
        print("=" * 60)
        return final_response
        
    except Exception as e:
        error_msg = f"Error processing query: {e}"
        print(f"\n[ERROR] {error_msg}\n")
        return error_msg

# -----------------------------------------------------------
#  MAIN EXECUTION
# -----------------------------------------------------------

if __name__ == "__main__":
    print("\n" + "="*60)
    print("  RAKSHAK AUTONOMOUS INTELLIGENCE RETRIEVAL")
    print("="*60)
    
    # Check if query provided as command line argument
    if len(sys.argv) > 1:
        query = " ".join(sys.argv[1:])
        autonomous_query(query)
    else:
        # Default autonomous queries for demonstration
        print("\n[MODE] Running autonomous intelligence gathering...\n")
        
        queries = [
            "What are the highest threat locations?",
            "List all weapons detected across all files",
            "Summarize recent incidents with gunshots"
        ]
        
        for query in queries:
            autonomous_query(query)
            print("\n")