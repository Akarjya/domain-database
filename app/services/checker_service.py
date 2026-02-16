"""
Domain Checker Service
Simplified for Google Index checking only (no availability check)
"""
import uuid
import sqlite3
from datetime import datetime
from typing import List, Dict, Any, Optional
from pathlib import Path

# Database path
DB_PATH = Path(__file__).resolve().parent.parent.parent / "data" / "domains.db"


def get_checker_connection():
    """Get database connection with row factory"""
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def init_checker_tables():
    """Initialize domain checker tables"""
    conn = get_checker_connection()
    cursor = conn.cursor()
    
    # Jobs table - tracks checking jobs
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS checker_jobs (
            id TEXT PRIMARY KEY,
            status TEXT DEFAULT 'pending',
            total_domains INTEGER DEFAULT 0,
            step1_total INTEGER DEFAULT 0,
            step1_completed INTEGER DEFAULT 0,
            step2_total INTEGER DEFAULT 0,
            step2_completed INTEGER DEFAULT 0,
            indexed_count INTEGER DEFAULT 0,
            homepage_indexed_count INTEGER DEFAULT 0,
            available_count INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            completed_at TIMESTAMP
        )
    ''')
    
    # Domain checks table - individual domain results
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS domain_checks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            job_id TEXT NOT NULL,
            domain TEXT NOT NULL,
            
            is_indexed INTEGER,
            indexed_pages INTEGER DEFAULT 0,
            homepage_indexed INTEGER,
            homepage_url TEXT,
            
            is_available INTEGER,
            is_premium INTEGER DEFAULT 0,
            
            status TEXT DEFAULT 'pending',
            error_message TEXT,
            checked_at TIMESTAMP,
            
            FOREIGN KEY (job_id) REFERENCES checker_jobs(id)
        )
    ''')
    
    # Indexes for performance
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_checks_job_id ON domain_checks(job_id)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_checks_status ON domain_checks(status)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_checks_homepage ON domain_checks(homepage_indexed)')
    
    conn.commit()
    conn.close()
    
    print("Checker tables initialized successfully")


class DomainChecker:
    """Handles domain checking job processing - Google Index only"""
    
    def __init__(self, conn=None):
        self.conn = conn or get_checker_connection()
    
    def create_job(self, domains: List[str]) -> str:
        """Create a new checking job"""
        job_id = str(uuid.uuid4())
        
        cursor = self.conn.cursor()
        
        # Insert job
        cursor.execute('''
            INSERT INTO checker_jobs (id, status, total_domains, step1_total)
            VALUES (?, 'pending', ?, ?)
        ''', (job_id, len(domains), len(domains)))
        
        # Insert domains
        for domain in domains:
            # Clean domain
            domain = domain.strip().lower()
            if domain:
                cursor.execute('''
                    INSERT INTO domain_checks (job_id, domain, status)
                    VALUES (?, ?, 'pending')
                ''', (job_id, domain))
        
        self.conn.commit()
        return job_id
    
    def get_job_status(self, job_id: str) -> Optional[Dict[str, Any]]:
        """Get current job status and progress (simplified - only index check)"""
        cursor = self.conn.cursor()
        
        cursor.execute('SELECT * FROM checker_jobs WHERE id = ?', (job_id,))
        row = cursor.fetchone()
        
        if not row:
            return None
        
        # Convert row to dict
        job = dict(row)
        
        step1_total = job["step1_total"] or 0
        step1_completed = job["step1_completed"] or 0
        
        return {
            "job_id": job["id"],
            "status": job["status"],
            "total_domains": job["total_domains"],
            "progress": {
                "completed": step1_completed,
                "total": step1_total,
                "percentage": round((step1_completed / step1_total * 100) if step1_total > 0 else 0)
            },
            "stats": {
                "indexed": job["indexed_count"] or 0,
                "homepage_indexed": job["homepage_indexed_count"] or 0
            },
            "created_at": job["created_at"],
            "completed_at": job["completed_at"]
        }
    
    def get_pending_domains(self, job_id: str, step: int = 1) -> List[Dict]:
        """Get domains pending for index check"""
        cursor = self.conn.cursor()
        
        # Get all pending domains for index check
        cursor.execute('''
            SELECT id, domain FROM domain_checks 
            WHERE job_id = ? AND status = 'pending'
        ''', (job_id,))
        
        return [{"id": row["id"], "domain": row["domain"]} for row in cursor.fetchall()]
    
    def update_index_result(self, check_id: int, result: Dict):
        """Update index check result for a domain"""
        cursor = self.conn.cursor()
        
        # Convert booleans to integers for SQLite
        is_indexed = 1 if result.get("is_indexed") else 0 if result.get("is_indexed") is False else None
        homepage_indexed = 1 if result.get("homepage_indexed") else 0 if result.get("homepage_indexed") is False else None
        
        cursor.execute('''
            UPDATE domain_checks SET
                is_indexed = ?,
                indexed_pages = ?,
                homepage_indexed = ?,
                homepage_url = ?,
                status = ?,
                error_message = ?,
                checked_at = ?
            WHERE id = ?
        ''', (
            is_indexed,
            result.get("indexed_pages", 0),
            homepage_indexed,
            result.get("homepage_url"),
            "error" if result.get("error") else "completed",
            result.get("error"),
            datetime.now().isoformat(),
            check_id
        ))
        
        self.conn.commit()
    
    def update_job_progress(self, job_id: str):
        """Recalculate and update job progress"""
        cursor = self.conn.cursor()
        
        # Count completed (not pending anymore)
        cursor.execute('''
            SELECT COUNT(*) FROM domain_checks 
            WHERE job_id = ? AND status != 'pending'
        ''', (job_id,))
        step1_completed = cursor.fetchone()[0]
        
        # Count indexed
        cursor.execute('''
            SELECT COUNT(*) FROM domain_checks 
            WHERE job_id = ? AND is_indexed = 1
        ''', (job_id,))
        indexed_count = cursor.fetchone()[0]
        
        # Count homepage indexed
        cursor.execute('''
            SELECT COUNT(*) FROM domain_checks 
            WHERE job_id = ? AND homepage_indexed = 1
        ''', (job_id,))
        homepage_indexed_count = cursor.fetchone()[0]
        
        # Update job
        cursor.execute('''
            UPDATE checker_jobs SET
                step1_completed = ?,
                indexed_count = ?,
                homepage_indexed_count = ?,
                updated_at = ?
            WHERE id = ?
        ''', (
            step1_completed,
            indexed_count,
            homepage_indexed_count,
            datetime.now().isoformat(),
            job_id
        ))
        
        self.conn.commit()
    
    def mark_job_status(self, job_id: str, status: str):
        """Update job status"""
        cursor = self.conn.cursor()
        
        completed_at = datetime.now().isoformat() if status == "completed" else None
        
        cursor.execute('''
            UPDATE checker_jobs SET status = ?, completed_at = ?, updated_at = ?
            WHERE id = ?
        ''', (status, completed_at, datetime.now().isoformat(), job_id))
        
        self.conn.commit()
    
    def get_results(self, job_id: str, result_type: str = "homepage_indexed") -> List[Dict]:
        """Get results for a completed job (only homepage indexed domains)"""
        cursor = self.conn.cursor()
        
        if result_type == "homepage_indexed":
            # All domains with homepage indexed
            cursor.execute('''
                SELECT * FROM domain_checks 
                WHERE job_id = ? AND homepage_indexed = 1
                ORDER BY indexed_pages DESC
            ''', (job_id,))
        else:
            # All indexed domains
            cursor.execute('''
                SELECT * FROM domain_checks 
                WHERE job_id = ? AND is_indexed = 1
                ORDER BY indexed_pages DESC
            ''', (job_id,))
        
        results = []
        for row in cursor.fetchall():
            results.append({
                "domain": row["domain"],
                "indexed_pages": row["indexed_pages"] or 0,
                "homepage_indexed": bool(row["homepage_indexed"]),
                "homepage_url": row["homepage_url"]
            })
        
        return results
    
    def close(self):
        """Close database connection"""
        if self.conn:
            self.conn.close()
