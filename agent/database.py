"""
Database for tracking agent progress and status.
"""
import sqlite3
import json
from typing import Dict, Any, List, Optional
from datetime import datetime
from pathlib import Path


class AgentDatabase:
    """SQLite database for tracking agent progress."""
    
    def __init__(self, db_path: str = None):
        if db_path is None:
            db_path = Path(__file__).parent / "agent_progress.db"
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(exist_ok=True)
        self._init_db()
    
    def _init_db(self):
        """Initialize database tables."""
        conn = sqlite3.connect(str(self.db_path))
        cursor = conn.cursor()
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                url TEXT NOT NULL,
                start_date TEXT,
                end_date TEXT,
                status TEXT DEFAULT 'pending',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS selector_collection (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id INTEGER,
                domain TEXT,
                selectors_json TEXT,
                pre_actions_json TEXT,
                action_types_json TEXT,
                navigation_actions_json TEXT,
                status TEXT DEFAULT 'pending',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (task_id) REFERENCES tasks(id)
            )
        """)
        
        try:
            cursor.execute("ALTER TABLE selector_collection ADD COLUMN pre_actions_json TEXT DEFAULT '[]'")
            conn.commit()
        except sqlite3.OperationalError:
            pass
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS data_collection (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id INTEGER,
                selector_id INTEGER,
                meetings_json TEXT,
                total_count INTEGER DEFAULT 0,
                status TEXT DEFAULT 'pending',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (task_id) REFERENCES tasks(id),
                FOREIGN KEY (selector_id) REFERENCES selector_collection(id)
            )
        """)
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS actions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id INTEGER,
                action_type TEXT,
                selector TEXT,
                target_url TEXT,
                description TEXT,
                status TEXT DEFAULT 'pending',
                result TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (task_id) REFERENCES tasks(id)
            )
        """)
        
        conn.commit()
        conn.close()
    
    def create_task(self, url: str, start_date: str, end_date: str) -> int:
        """Create a new task and return task_id."""
        conn = sqlite3.connect(str(self.db_path))
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT INTO tasks (url, start_date, end_date, status)
            VALUES (?, ?, ?, 'pending')
        """, (url, start_date, end_date))
        
        task_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return task_id
    
    def update_task_status(self, task_id: int, status: str):
        """Update task status."""
        conn = sqlite3.connect(str(self.db_path))
        cursor = conn.cursor()
        
        cursor.execute("""
            UPDATE tasks 
            SET status = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
        """, (status, task_id))
        
        conn.commit()
        conn.close()
    
    def get_task(self, task_id: int) -> Optional[Dict[str, Any]]:
        """Get task by ID."""
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute("SELECT * FROM tasks WHERE id = ?", (task_id,))
        row = cursor.fetchone()
        conn.close()
        
        if row:
            return dict(row)
        return None
    
    def get_pending_tasks(self) -> List[Dict[str, Any]]:
        """Get all pending tasks."""
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute("SELECT * FROM tasks WHERE status = 'pending' ORDER BY created_at")
        rows = cursor.fetchall()
        conn.close()
        
        return [dict(row) for row in rows]
    
    def save_selectors(self, task_id: int, domain: str, selectors: Dict[str, Any], action_types: List[str], navigation_actions: List[Dict[str, Any]] = None, pre_actions: List[Dict[str, Any]] = None) -> int:
        """Save collected selectors."""
        conn = sqlite3.connect(str(self.db_path))
        cursor = conn.cursor()
        
        nav_actions_json = json.dumps(navigation_actions) if navigation_actions else "[]"
        pre_actions_json = json.dumps(pre_actions) if pre_actions else "[]"
        
        cursor.execute("""
            INSERT INTO selector_collection (task_id, domain, selectors_json, pre_actions_json, action_types_json, navigation_actions_json, status)
            VALUES (?, ?, ?, ?, ?, ?, 'completed')
        """, (task_id, domain, json.dumps(selectors), pre_actions_json, json.dumps(action_types), nav_actions_json))
        
        selector_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return selector_id
    
    def get_selectors(self, task_id: int) -> Optional[Dict[str, Any]]:
        """Get selectors for a task."""
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT * FROM selector_collection 
            WHERE task_id = ? AND status = 'completed'
            ORDER BY created_at DESC LIMIT 1
        """, (task_id,))
        
        row = cursor.fetchone()
        conn.close()
        
        if row:
            data = dict(row)
            data['selectors'] = json.loads(data['selectors_json'])
            data['action_types'] = json.loads(data['action_types_json'])
            nav_actions_json = data.get('navigation_actions_json', '[]')
            data['navigation_actions'] = json.loads(nav_actions_json) if nav_actions_json else []
            pre_actions_json = data.get('pre_actions_json', '[]')
            data['pre_actions'] = json.loads(pre_actions_json) if pre_actions_json else []
            return data
        return None
    
    def save_action(self, task_id: int, action_type: str, selector: str = None, 
                   target_url: str = None, description: str = None, status: str = "pending", 
                   result: str = None) -> int:
        """Save an action."""
        conn = sqlite3.connect(str(self.db_path))
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT INTO actions (task_id, action_type, selector, target_url, description, status, result)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (task_id, action_type, selector, target_url, description, status, result))
        
        action_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return action_id
    
    def update_action_status(self, action_id: int, status: str, result: str = None):
        """Update action status."""
        conn = sqlite3.connect(str(self.db_path))
        cursor = conn.cursor()
        
        cursor.execute("""
            UPDATE actions 
            SET status = ?, result = ?
            WHERE id = ?
        """, (status, result, action_id))
        
        conn.commit()
        conn.close()
    
    def save_meetings(self, task_id: int, selector_id: int, meetings: List[Dict[str, Any]]) -> int:
        """Save collected meetings."""
        conn = sqlite3.connect(str(self.db_path))
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT INTO data_collection (task_id, selector_id, meetings_json, total_count, status)
            VALUES (?, ?, ?, ?, 'completed')
        """, (task_id, selector_id, json.dumps(meetings), len(meetings)))
        
        collection_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return collection_id
    
    def get_task_progress(self, task_id: int) -> Dict[str, Any]:
        """Get complete progress for a task."""
        task = self.get_task(task_id)
        if not task:
            return {}
        
        selectors = self.get_selectors(task_id)
        
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT * FROM data_collection 
            WHERE task_id = ? AND status = 'completed'
            ORDER BY created_at DESC LIMIT 1
        """, (task_id,))
        
        data_row = cursor.fetchone()
        conn.close()
        
        progress = {
            "task": task,
            "selectors_collected": selectors is not None,
            "selectors": selectors,
            "data_collected": data_row is not None if data_row else False,
            "meetings_count": json.loads(data_row['meetings_json']).__len__() if data_row else 0
        }
        
        return progress

