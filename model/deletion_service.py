"""
File Deletion Service for Rakshak Intelligence System

Handles deletion of processed files and all associated data including:
- Source files from processed directory
- Analysis results (JSON files)
- Vector embeddings from ChromaDB
"""

import os
import shutil
from pathlib import Path
from typing import Dict, Any, List, Optional
import chromadb
from datetime import datetime
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Directory paths
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
PROCESSED_DIR = DATA_DIR / "processed"
RESULT_DIR = DATA_DIR / "result"
CHROMA_DB_DIR = DATA_DIR / "chroma_db"


class FileDeletionService:
    """Service for handling file deletion operations"""
    
    def __init__(self):
        """Initialize the deletion service with ChromaDB connection"""
        self.processed_dir = PROCESSED_DIR
        self.result_dir = RESULT_DIR
        
        # Initialize ChromaDB client
        try:
            self.chroma_client = chromadb.PersistentClient(path=str(CHROMA_DB_DIR))
            # FIX: Use get_or_create_collection to prevent initialization errors
            self.collection = self.chroma_client.get_or_create_collection(name="rakshak_intel_logs")
            logger.info("ChromaDB connection established")
        except Exception as e:
            logger.error(f"Failed to connect to ChromaDB: {e}")
            self.chroma_client = None
            self.collection = None
    
    def _delete_summaries(self):
        """Delete all consolidated summary files to prevent stale data in UI"""
        summary_files = [
            DATA_DIR / "jsonsummary" / "images_summary.json",
            DATA_DIR / "jsonsummary" / "videos_summary.json",
            DATA_DIR / "jsonsummary" / "audios_summary.json",
            DATA_DIR / "jsonsummary" / "texts_summary.json",
            DATA_DIR / "final_intel" / "GLOBAL_SITUATION_REPORT.json"
        ]
        for spath in summary_files:
            if spath.exists():
                try:
                    spath.unlink()
                    logger.info(f"Deleted stale summary: {spath}")
                except Exception as e:
                    logger.error(f"Failed to delete summary {spath}: {e}")

    def _get_file_type(self, filename: str) -> Optional[str]:
        """Determine file type from extension"""
        ext = Path(filename).suffix.lower()
        
        if ext in ['.jpg', '.jpeg', '.png', '.bmp']:
            return 'image'
        elif ext in ['.mp4', '.avi', '.mov', '.mkv', '.webm']:
            return 'video'
        elif ext in ['.mp3', '.wav', '.flac', '.m4a']:
            return 'audio'
        elif ext in ['.txt', '.pdf', '.csv', '.md']:
            return 'text'
        else:
            return None
    
    def delete_file(self, filename: str) -> Dict[str, Any]:
        """
        Delete a single file and all associated data
        
        Args:
            filename: Name of the file to delete
            
        Returns:
            Dictionary containing deletion results
        """
        logger.info(f"Starting deletion process for: {filename}")
        
        result = {
            "success": False,
            "deleted": {
                "file": None,
                "analysis": None,
                "embeddings": 0
            },
            "errors": []
        }
        
        try:
            # 1. Validate file exists
            file_path = self.processed_dir / filename
            if not file_path.exists():
                result["errors"].append(f"File not found: {filename}")
                logger.warning(f"File not found: {filename}")
                return result
            
            # 2. Determine file type
            file_type = self._get_file_type(filename)
            if not file_type:
                result["errors"].append(f"Unknown file type: {filename}")
                logger.warning(f"Unknown file type: {filename}")
                return result
            
            # 3. Delete from processed directory
            try:
                file_path.unlink()
                result["deleted"]["file"] = str(file_path)
                logger.info(f"Deleted file: {file_path}")
            except Exception as e:
                result["errors"].append(f"Failed to delete file: {str(e)}")
                logger.error(f"Failed to delete file {filename}: {e}")
                return result
            
            # 4. Delete analysis result JSON
            result_filename = Path(filename).stem + "_RESULT.json"
            result_path = self.result_dir / file_type / result_filename
            
            if result_path.exists():
                try:
                    result_path.unlink()
                    result["deleted"]["analysis"] = str(result_path)
                    logger.info(f"Deleted analysis: {result_path}")
                except Exception as e:
                    result["errors"].append(f"Failed to delete analysis: {str(e)}")
                    logger.error(f"Failed to delete analysis {result_filename}: {e}")
            else:
                logger.info(f"No analysis file found: {result_path}")
            
            # 5. Delete from ChromaDB
            embeddings_deleted = self.delete_from_chromadb(filename)
            result["deleted"]["embeddings"] = embeddings_deleted
            
            # Mark as successful if file was deleted (even if other steps had issues)
            result["success"] = True
            logger.info(f"Successfully deleted {filename} and associated data")
            
        except Exception as e:
            result["errors"].append(f"Unexpected error: {str(e)}")
            logger.error(f"Unexpected error during deletion of {filename}: {e}")
        
        return result
    
    def delete_all_files(self) -> Dict[str, Any]:
        """
        Delete all processed files and associated data
        
        Returns:
            Dictionary containing bulk deletion results
        """
        logger.info("Starting bulk deletion process")
        
        result = {
            "success": False,
            "deleted": {
                "files": 0,
                "analyses": 0,
                "embeddings": 0
            },
            "errors": []
        }
        
        try:
            # 1. List all files in processed directory
            if not self.processed_dir.exists():
                result["errors"].append("Processed directory not found")
                logger.warning("Processed directory not found")
                return result
            
            files = [f for f in self.processed_dir.iterdir() if f.is_file()]
            
            if not files:
                logger.info("No files to delete")
                result["success"] = True
                return result
            
            # 2. Delete each file
            for file_path in files:
                filename = file_path.name
                deletion_result = self.delete_file(filename)
                
                if deletion_result["success"]:
                    result["deleted"]["files"] += 1
                    if deletion_result["deleted"]["analysis"]:
                        result["deleted"]["analyses"] += 1
                    result["deleted"]["embeddings"] += deletion_result["deleted"]["embeddings"]
                else:
                    result["errors"].extend(deletion_result["errors"])
            
            # 3. Clear ChromaDB collection (ensure all embeddings are removed)
            if self.collection:
                try:
                    # Get all IDs and delete them
                    all_data = self.collection.get()
                    if all_data['ids']:
                        self.collection.delete(ids=all_data['ids'])
                        logger.info(f"Cleared ChromaDB collection: {len(all_data['ids'])} embeddings")
                except Exception as e:
                    result["errors"].append(f"Failed to clear ChromaDB: {str(e)}")
                    logger.error(f"Failed to clear ChromaDB: {e}")
            
            # 4. Delete stale summary files
            self._delete_summaries()

            result["success"] = True
            logger.info(f"Bulk deletion complete: {result['deleted']['files']} files deleted")
            
        except Exception as e:
            result["errors"].append(f"Unexpected error during bulk deletion: {str(e)}")
            logger.error(f"Unexpected error during bulk deletion: {e}")
        
        return result
    
    def delete_from_chromadb(self, filename: str) -> int:
        """
        Remove embeddings from ChromaDB by source metadata
        
        Args:
            filename: Source filename to match in metadata
            
        Returns:
            Number of embeddings deleted
        """
        if not self.collection:
            logger.warning("ChromaDB collection not available")
            return 0
        
        try:
            # Query for all chunks with this source
            results = self.collection.get(
                where={"source": filename}
            )
            
            if results['ids']:
                # Delete all matching embeddings
                self.collection.delete(ids=results['ids'])
                count = len(results['ids'])
                logger.info(f"Deleted {count} embeddings for {filename}")
                return count
            else:
                logger.info(f"No embeddings found for {filename}")
                return 0
                
        except Exception as e:
            logger.error(f"Failed to delete embeddings for {filename}: {e}")
            return 0
    
    def get_file_count(self) -> int:
        """Get the total number of processed files"""
        if not self.processed_dir.exists():
            return 0
        
        files = [f for f in self.processed_dir.iterdir() if f.is_file()]
        return len(files)
    
    def file_exists(self, filename: str) -> bool:
        """Check if a file exists in the processed directory"""
        file_path = self.processed_dir / filename
        return file_path.exists()
