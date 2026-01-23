"""
MongoDB Store - Document storage for domains and extraction results.
"""
from typing import Dict, Any, Optional, List
from datetime import datetime
from functools import lru_cache

from ..config import settings


# Lazy MongoDB client
_mongo_client = None


def get_mongodb_client():
    """Get or create MongoDB client."""
    global _mongo_client
    if _mongo_client is None:
        try:
            from pymongo import MongoClient
            _mongo_client = MongoClient(
                settings.mongodb_uri,
                serverSelectionTimeoutMS=5000,
                tlsAllowInvalidCertificates=True,
            )
        except ImportError:
            raise ImportError("pymongo required: pip install pymongo")
    return _mongo_client


class MongoDBStore:
    """
    MongoDB store for domain queue and extraction results.
    """
    
    def __init__(self, database: str = None):
        self.client = get_mongodb_client()
        self.db = self.client.get_database(database or settings.mongodb_database)
    
    # === Domain Queue Methods ===
    
    def get_pending_domain(self) -> Optional[Dict[str, Any]]:
        """Get the next pending domain to scrape."""
        domain = self.db.domains.find_one_and_update(
            {"status": "pending"},
            {"$set": {"status": "processing", "started_at": datetime.now()}},
        )
        if domain:
            domain["_id"] = str(domain["_id"])
        return domain
    
    def add_domain(self, url: str, metadata: Dict[str, Any] = None) -> str:
        """Add a domain to the queue."""
        doc = {
            "url": url,
            "status": "pending",
            "created_at": datetime.now(),
            **(metadata or {}),
        }
        result = self.db.domains.insert_one(doc)
        return str(result.inserted_id)
    
    def update_domain_status(
        self,
        url: str,
        status: str,
        error: str = None,
        result: Dict[str, Any] = None,
    ) -> bool:
        """Update domain scraping status."""
        update = {
            "$set": {
                "status": status,
                "updated_at": datetime.now(),
            }
        }
        
        if error:
            update["$set"]["last_error"] = error
        if result:
            update["$set"]["result"] = result
        
        res = self.db.domains.update_one({"url": url}, update)
        return res.modified_count > 0
    
    def list_domains(
        self,
        status: str = None,
        limit: int = 100,
    ) -> List[Dict[str, Any]]:
        """List domains with optional status filter."""
        query = {"status": status} if status else {}
        cursor = self.db.domains.find(query).limit(limit)
        
        results = []
        for doc in cursor:
            doc["_id"] = str(doc["_id"])
            results.append(doc)
        return results
    
    # === Meeting Results Methods ===
    
    def store_meeting(self, meeting: Dict[str, Any]) -> str:
        """Store a single meeting record."""
        meeting["stored_at"] = datetime.now()
        result = self.db.meetings.insert_one(meeting)
        return str(result.inserted_id)
    
    def store_meetings_batch(self, meetings: List[Dict[str, Any]]) -> List[str]:
        """Store multiple meeting records."""
        for meeting in meetings:
            meeting["stored_at"] = datetime.now()
        
        result = self.db.meetings.insert_many(meetings)
        return [str(id) for id in result.inserted_ids]
    
    def find_meetings(
        self,
        query: Dict[str, Any] = None,
        limit: int = 100,
    ) -> List[Dict[str, Any]]:
        """Find meetings matching query."""
        cursor = self.db.meetings.find(query or {}).limit(limit)
        
        results = []
        for doc in cursor:
            doc["_id"] = str(doc["_id"])
            results.append(doc)
        return results
    
    def count_meetings(self, query: Dict[str, Any] = None) -> int:
        """Count meetings matching query."""
        return self.db.meetings.count_documents(query or {})
    
    # === Extraction Log Methods ===
    
    def log_extraction(
        self,
        url: str,
        domain_folder: str,
        success: bool,
        items_count: int,
        error: str = None,
        metadata: Dict[str, Any] = None,
    ) -> str:
        """Log an extraction attempt."""
        doc = {
            "url": url,
            "domain_folder": domain_folder,
            "success": success,
            "items_count": items_count,
            "error": error,
            "timestamp": datetime.now(),
            **(metadata or {}),
        }
        result = self.db.extraction_logs.insert_one(doc)
        return str(result.inserted_id)
    
    def get_extraction_history(
        self,
        url: str = None,
        domain_folder: str = None,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        """Get extraction history for a URL or domain."""
        query = {}
        if url:
            query["url"] = url
        if domain_folder:
            query["domain_folder"] = domain_folder
        
        cursor = (
            self.db.extraction_logs
            .find(query)
            .sort("timestamp", -1)
            .limit(limit)
        )
        
        results = []
        for doc in cursor:
            doc["_id"] = str(doc["_id"])
            results.append(doc)
        return results
    
    # === Utility Methods ===
    
    def ping(self) -> bool:
        """Check if MongoDB is accessible."""
        try:
            self.client.admin.command("ping")
            return True
        except Exception:
            return False
    
    def get_stats(self) -> Dict[str, Any]:
        """Get database statistics."""
        return {
            "domains_total": self.db.domains.count_documents({}),
            "domains_pending": self.db.domains.count_documents({"status": "pending"}),
            "domains_completed": self.db.domains.count_documents({"status": "completed"}),
            "domains_failed": self.db.domains.count_documents({"status": "failed"}),
            "meetings_total": self.db.meetings.count_documents({}),
            "extractions_total": self.db.extraction_logs.count_documents({}),
        }
