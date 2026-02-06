from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import os
import json
import glob
from typing import List
from pathlib import Path
from dotenv import load_dotenv

# --- NEW IMPORTS FOR BACKGROUND MONITORING ---
import threading
import time
from contextlib import asynccontextmanager

# --- IMPORT YOUR AI MODULES ---
# Ensure these files have a callable function, e.g., main() or run()
import main as ai_engine 
import aggregator
import kg_buillder
from deletion_service import FileDeletionService

load_dotenv()

# --- 1. ROBUST PATH CONFIGURATION ---
BASE_DIR = Path(__file__).resolve().parent

DATA_DIR = BASE_DIR / "data"
RESULT_DIR = DATA_DIR / "result"
SUMMARY_DIR = DATA_DIR / "jsonsummary"
AI_INPUT_DIR = DATA_DIR / "incoming"
AGGRIGATOR_DIR = DATA_DIR/"final_intel"

# Result Sub-directories
IMAGE_RESULT_PATH = RESULT_DIR / "image"
VIDEO_RESULT_PATH = RESULT_DIR / "video"
TEXT_RESULT_PATH = RESULT_DIR / "text"
AUDIO_RESULT_PATH = RESULT_DIR / "audio"

IMAGE_SUMMARY_PATH = SUMMARY_DIR / "images_summary.json"
TEXT_SUMMARY_PATH = SUMMARY_DIR / "texts_summary.json"
VIDEO_SUMMARY_PATH = SUMMARY_DIR / "videos_summary.json"
AUDIO_SUMMARY_PATH = SUMMARY_DIR / "audios_summary.json"
AGGRIGATOR_PATH = AGGRIGATOR_DIR/"GLOBAL_SITUATION_REPORT.json"

# Ensure all paths exist
for path in [AI_INPUT_DIR, IMAGE_RESULT_PATH, VIDEO_RESULT_PATH, TEXT_RESULT_PATH, AUDIO_RESULT_PATH, SUMMARY_DIR]:
    path.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------
# 👁️ WATCHER 1: INPUT SENTINEL (Triggers main.py)
# ---------------------------------------------------------
def incoming_watcher_loop():
    """Monitors 'incoming' and runs the AI Engine (main.py)."""
    print(">>> 👁️ INPUT SENTINEL: Started monitoring data/incoming")
    
    last_processed_files = set()
    
    while True:
        try:
            # Check for files in incoming, ignoring hidden files
            if AI_INPUT_DIR.exists():
                current_files = set([f for f in os.listdir(AI_INPUT_DIR) 
                                     if os.path.isfile(os.path.join(AI_INPUT_DIR, f)) 
                                     and not f.startswith('.')])

                # LOGIC FIX: If directory is empty, we must reset last_processed_files 
                # so that re-uploading the same filename triggers processing again.
                if not current_files and last_processed_files:
                    last_processed_files = set()

                new_files = current_files - last_processed_files
                
                if new_files:
                    print(f"\n[Input Watcher] 🚨 New Input Detected: {list(new_files)}")
                    print(f"[Input Watcher] 🚀 Triggering AI Engine (main.py)...")
                    
                    # Buffer for write operations
                    time.sleep(2)
                    
                    # ⚡ TRIGGER MAIN.PY
                    ai_engine.run_hybrid_system() 
                    
                    print(f"[Input Watcher] ✅ AI Processing Complete. Waiting for results...")
                    
                    # Update state ONLY after successful run
                    # Note: run_hybrid_system moves files out of incoming, 
                    # so current_files will likely be empty on next loop anyway.
                    last_processed_files = current_files.copy()
            
            time.sleep(3) # Reduced sleep for better responsiveness
            
        except Exception as e:
            print(f"⚠️ Input Watcher Error: {e}")
            time.sleep(5)

# ---------------------------------------------------------
# 👁️ WATCHER 2: RESULT AGGREGATOR (Triggers Aggregator & KG)
# ---------------------------------------------------------
def result_watcher_loop():
    """
    Monitors 'data/result' subfolders. 
    If new JSONs appear, it runs Aggregator -> KG Builder.
    """
    print(">>> 🧠 AGGREGATOR SENTINEL: Started monitoring data/result/*")
    
    # Track files in all 4 subfolders
    def get_all_result_files():
        files = set()
        subfolders = [IMAGE_RESULT_PATH, VIDEO_RESULT_PATH, TEXT_RESULT_PATH, AUDIO_RESULT_PATH]
        for folder in subfolders:
            if folder.exists():
                for f in folder.glob("*.json"):
                    files.add(str(f)) # Use full path to be unique
        return files

    last_known_results = get_all_result_files()

    while True:
        try:
            current_results = get_all_result_files()
            
            # Reset if results are deleted (e.g. bulk delete)
            if not current_results and last_known_results:
                last_known_results = set()

            new_results = current_results - last_known_results

            if new_results:
                print(f"\n[Result Watcher] 🔎 New Analysis Found: {len(new_results)} new file(s)")
                print(f"[Result Watcher] ⏳ Waiting for file writes to settle...")
                
                # Wait longer here to ensure main.py has fully finished writing all files
                time.sleep(4) 

                print(f"[Result Watcher] 🔗 Running Aggregator...")
                # ⚡ TRIGGER AGGREGATOR
                try:
                    aggregator.main() 
                except Exception as e:
                    print(f"⚠️ Aggregator Failed: {e}")
                    # Try as script if function fails
                    os.system(f"python aggregator.py")

                print(f"[Result Watcher] 🕸️ Running KG Builder...")
                # ⚡ TRIGGER KG BUILDER
                try:
                    kg_buillder.main()
                except Exception as e:
                     print(f"⚠️ KG Builder Failed: {e}. (Ensure Neo4j is running for Graph features)")

                print(f"[Result Watcher] ✅ Background tasks complete.")
                
                last_known_results = current_results.copy()

            time.sleep(5)

        except Exception as e:
            print(f"⚠️ Result Watcher Error: {e}")
            time.sleep(5)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Run BOTH watchers in separate threads
    
    # Thread 1: Watches incoming -> triggers main.py
    input_thread = threading.Thread(target=incoming_watcher_loop, daemon=True)
    input_thread.start()

    # Thread 2: Watches results -> triggers aggregator & KG
    result_thread = threading.Thread(target=result_watcher_loop, daemon=True)
    result_thread.start()
    
    yield
    # Shutdown: Threads die automatically because daemon=True

# ---------------------------------------------------------
# APP INITIALIZATION
# ---------------------------------------------------------
app = FastAPI(lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], # Adjusted for dev
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.post("/process")
async def process_image(body: dict):
    try:
        # MOCK IMPLEMENTATION (S3 Removed)
        # In this local mode, we assume the file is somehow placed in 'data/incoming'
        # or we just trigger the pipeline manually.
        
        raw_key = body.get("key")
        if not raw_key:
            return JSONResponse(content={"error": "Missing 'key'"}, status_code=400)
            
        filename = raw_key.split("/")[-1]
        
        print(f"🔄 Mock Process Request for: {filename}")
        print("   (Ensure the file is manually placed in model/data/incoming for the watcher to pick it up)")

        return {
            "success": True,
            "message": "Request received. Please ensure file is in 'data/incoming' to start processing.",
            "file": filename
        }

    except Exception as e:
        return JSONResponse(content={"error": str(e)}, status_code=500)

# --- GET ENDPOINTS ---
# (Keep your existing get endpoints here: /imagedata, /textdata, etc.)

def read_json_safe(path, category):
    path_obj = Path(path)
    if not path_obj.exists():
        return {"status": "No data", "data": []}
    try:
        with open(path_obj, "r") as f: 
            return json.load(f)
    except Exception:
        return {"status": "Error reading file"}
    
    
@app.get("/aggregator") # Fixed typo in route name
def get_aggregator_data(): 
    return read_json_safe(AGGRIGATOR_PATH, "aggregator")

@app.get("/imagedata")
def get_imagedata(): return read_json_safe(IMAGE_SUMMARY_PATH, "image")

@app.get("/textdata")
def get_textdata(): return read_json_safe(TEXT_SUMMARY_PATH, "text")

@app.get("/videodata")
def get_videodata(): return read_json_safe(VIDEO_SUMMARY_PATH, "video")

@app.get("/audiodata")
def get_audiodata(): return read_json_safe(AUDIO_SUMMARY_PATH, "audio")

# --- DYNAMIC ENDPOINTS ---
def get_files_from_folder(folder_path):
    folder = Path(folder_path)
    if not folder.exists(): return []
    json_files = folder.glob("*.json")
    data = []
    for fp in json_files:
        try:
            with open(fp, "r", encoding="utf-8") as f:
                data.append({"filename": fp.name, "content": json.load(f)})
        except: continue
    return data

@app.get("/image")
def get_dynamic_images(): return get_files_from_folder(IMAGE_RESULT_PATH)

@app.get("/video")
def get_dynamic_videos(): return get_files_from_folder(VIDEO_RESULT_PATH)

@app.get("/audio")
def get_dynamic_audios(): return get_files_from_folder(AUDIO_RESULT_PATH)

@app.get("/text")
def get_dynamic_texts(): return get_files_from_folder(TEXT_RESULT_PATH)

@app.get("/status")
def get_status():
    return {
        "status": "active",
        "watchers": ["input_sentinel", "aggregator_sentinel"],
        "message": "System is monitoring incoming files and automatically aggregating results."
    }

# ---------------------------------------------------------
# 🗑️ DELETE ENDPOINT - File Deletion
# ---------------------------------------------------------

# Initialize deletion service
deletion_service = FileDeletionService()

@app.delete("/files")
async def delete_files(filename: str = None, bulk: bool = False):
    """
    Delete processed files and associated data
    
    Query Parameters:
    - filename: Name of file to delete (for single deletion)
    - bulk: Set to true to delete all files
    
    Returns:
    - success: Boolean indicating operation success
    - deleted: Dictionary with deletion details
    - regenerating: Boolean indicating if reports are being regenerated
    - errors: List of any errors encountered
    """
    try:
        # Bulk deletion
        if bulk:
            print(f"\n[DELETE API] 🗑️ Bulk deletion requested")
            
            result = deletion_service.delete_all_files()
            
            if result["success"]:
                # Trigger background regeneration
                def regenerate_reports():
                    try:
                        print("[DELETE API] 🔄 Regenerating reports after bulk deletion...")
                        # No need to delete summaries here, deletion_service already did it synchronously
                        ai_engine.generate_category_summaries()
                        aggregator.main()
                        print("[DELETE API] ✅ Reports regenerated")
                    except Exception as e:
                        print(f"[DELETE API] ⚠️ Report regeneration failed: {e}")
                
                # Run in background thread
                regen_thread = threading.Thread(target=regenerate_reports, daemon=True)
                regen_thread.start()
                
                return JSONResponse(
                    status_code=200,
                    content={
                        "success": True,
                        "deleted": result["deleted"],
                        "regenerating": True,
                        "errors": result.get("errors", [])
                    }
                )
            else:
                return JSONResponse(
                    status_code=500,
                    content={
                        "success": False,
                        "error": "Bulk deletion failed",
                        "errors": result.get("errors", [])
                    }
                )
        
        # Single file deletion
        elif filename:
            print(f"\n[DELETE API] 🗑️ Delete requested for: {filename}")
            
            # Validate filename
            if not deletion_service.file_exists(filename):
                return JSONResponse(
                    status_code=404,
                    content={
                        "success": False,
                        "error": f"File not found: {filename}"
                    }
                )
            
            result = deletion_service.delete_file(filename)
            
            if result["success"]:
                # FIX: Delete summaries synchronously to prevent stale UI data
                deletion_service._delete_summaries()

                # Trigger background regeneration
                def regenerate_reports():
                    try:
                        print(f"[DELETE API] 🔄 Regenerating reports after deleting {filename}...")
                        ai_engine.generate_category_summaries()
                        aggregator.main()
                        print("[DELETE API] ✅ Reports regenerated")
                    except Exception as e:
                        print(f"[DELETE API] ⚠️ Report regeneration failed: {e}")
                
                # Run in background thread
                regen_thread = threading.Thread(target=regenerate_reports, daemon=True)
                regen_thread.start()
                
                return JSONResponse(
                    status_code=200,
                    content={
                        "success": True,
                        "deleted": result["deleted"],
                        "regenerating": True,
                        "errors": result.get("errors", [])
                    }
                )
            else:
                return JSONResponse(
                    status_code=500,
                    content={
                        "success": False,
                        "error": "Deletion failed",
                        "errors": result.get("errors", [])
                    }
                )
        
        # Missing parameters
        else:
            return JSONResponse(
                status_code=400,
                content={
                    "success": False,
                    "error": "Missing required parameter: 'filename' or 'bulk=true'"
                }
            )
    
    except Exception as e:
        print(f"[DELETE API] ❌ Error: {e}")
        return JSONResponse(
            status_code=500,
            content={
                "success": False,
                "error": str(e)
            }
        )

@app.get("/files/count")
async def get_file_count():
    """Get the total number of processed files"""
    try:
        count = deletion_service.get_file_count()
        return {
            "success": True,
            "count": count
        }
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={
                "success": False,
                "error": str(e)
            }
        )