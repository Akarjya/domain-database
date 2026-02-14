"""
Database operations for Domain Database
SQLite with FTS5 for full-text search
"""
import sqlite3
import os
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
from contextlib import contextmanager
from datetime import date

# Database path
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "domains.db"


def get_db_path() -> Path:
    """Get database path, create data directory if needed"""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    return DB_PATH


@contextmanager
def get_connection():
    """Context manager for database connections"""
    conn = sqlite3.connect(get_db_path(), timeout=30.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")  # Better concurrent access
    conn.execute("PRAGMA synchronous=NORMAL")  # Faster writes
    conn.execute("PRAGMA cache_size=-64000")  # 64MB cache
    conn.execute("PRAGMA temp_store=MEMORY")
    try:
        yield conn
        conn.commit()
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()


def init_database():
    """Initialize database with schema and indexes"""
    with get_connection() as conn:
        cursor = conn.cursor()
        
        # Main domains table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS domains (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                full_domain TEXT NOT NULL UNIQUE,
                domain_name TEXT NOT NULL,
                extension TEXT NOT NULL,
                length INTEGER NOT NULL,
                has_numbers INTEGER DEFAULT 0,
                has_hyphens INTEGER DEFAULT 0,
                is_clean INTEGER DEFAULT 1,
                date_added DATE NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Import statistics table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS import_stats (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date_imported DATE NOT NULL,
                filename TEXT,
                total_rows INTEGER,
                imported INTEGER,
                duplicates INTEGER,
                blocked_adult INTEGER,
                blocked_special INTEGER,
                blocked_invalid INTEGER,
                imported_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Create indexes for fast queries
        indexes = [
            "CREATE INDEX IF NOT EXISTS idx_extension ON domains(extension)",
            "CREATE INDEX IF NOT EXISTS idx_date ON domains(date_added)",
            "CREATE INDEX IF NOT EXISTS idx_length ON domains(length)",
            "CREATE INDEX IF NOT EXISTS idx_domain_name ON domains(domain_name)",
            "CREATE INDEX IF NOT EXISTS idx_is_clean ON domains(is_clean)",
            "CREATE INDEX IF NOT EXISTS idx_has_numbers ON domains(has_numbers)",
            "CREATE INDEX IF NOT EXISTS idx_has_hyphens ON domains(has_hyphens)",
            "CREATE INDEX IF NOT EXISTS idx_ext_date ON domains(extension, date_added)",
            "CREATE INDEX IF NOT EXISTS idx_ext_length ON domains(extension, length)",
            "CREATE INDEX IF NOT EXISTS idx_clean_ext ON domains(is_clean, extension)",
        ]
        
        for idx_sql in indexes:
            cursor.execute(idx_sql)
        
        # FTS5 virtual table for full-text search
        cursor.execute("""
            CREATE VIRTUAL TABLE IF NOT EXISTS domains_fts USING fts5(
                domain_name,
                content='domains',
                content_rowid='id'
            )
        """)
        
        # Triggers to keep FTS in sync
        cursor.execute("""
            CREATE TRIGGER IF NOT EXISTS domains_ai AFTER INSERT ON domains BEGIN
                INSERT INTO domains_fts(rowid, domain_name) VALUES (new.id, new.domain_name);
            END
        """)
        
        cursor.execute("""
            CREATE TRIGGER IF NOT EXISTS domains_ad AFTER DELETE ON domains BEGIN
                INSERT INTO domains_fts(domains_fts, rowid, domain_name) VALUES('delete', old.id, old.domain_name);
            END
        """)
        
        cursor.execute("""
            CREATE TRIGGER IF NOT EXISTS domains_au AFTER UPDATE ON domains BEGIN
                INSERT INTO domains_fts(domains_fts, rowid, domain_name) VALUES('delete', old.id, old.domain_name);
                INSERT INTO domains_fts(rowid, domain_name) VALUES (new.id, new.domain_name);
            END
        """)
        
        conn.commit()
        print(f"Database initialized at: {get_db_path()}")


def insert_domains_bulk(domains: List[Dict[str, Any]]) -> Tuple[int, int]:
    """
    Bulk insert domains, skip duplicates
    Returns: (inserted_count, duplicate_count)
    """
    if not domains:
        return 0, 0
    
    inserted = 0
    duplicates = 0
    
    with get_connection() as conn:
        cursor = conn.cursor()
        
        for domain in domains:
            try:
                cursor.execute("""
                    INSERT INTO domains (
                        full_domain, domain_name, extension, length,
                        has_numbers, has_hyphens, is_clean, date_added
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    domain['full_domain'],
                    domain['domain_name'],
                    domain['extension'],
                    domain['length'],
                    1 if domain.get('has_numbers', False) else 0,
                    1 if domain.get('has_hyphens', False) else 0,
                    1 if domain.get('is_clean', True) else 0,
                    domain['date_added']
                ))
                inserted += 1
            except sqlite3.IntegrityError:
                # Duplicate domain
                duplicates += 1
        
        conn.commit()
    
    return inserted, duplicates


def save_import_stats(stats: Dict[str, Any]):
    """Save import statistics"""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO import_stats (
                date_imported, filename, total_rows, imported,
                duplicates, blocked_adult, blocked_special, blocked_invalid
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            stats.get('date_imported'),
            stats.get('filename'),
            stats.get('total_rows', 0),
            stats.get('imported', 0),
            stats.get('duplicates', 0),
            stats.get('blocked_adult', 0),
            stats.get('blocked_special', 0),
            stats.get('blocked_invalid', 0)
        ))
        conn.commit()


def search_domains(
    search: Optional[str] = None,
    extensions: Optional[List[str]] = None,
    exclude_extensions: Optional[List[str]] = None,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    min_length: Optional[int] = None,
    max_length: Optional[int] = None,
    has_numbers: Optional[bool] = None,
    has_hyphens: Optional[bool] = None,
    clean_only: bool = True,
    sort_by: str = "date_added",
    sort_order: str = "desc",
    page: int = 1,
    per_page: int = 100
) -> Tuple[List[Dict], int]:
    """
    Search domains with filters
    Returns: (domains_list, total_count)
    """
    with get_connection() as conn:
        cursor = conn.cursor()
        
        # Build WHERE clause
        conditions = []
        params = []
        
        # Text search using FTS
        if search:
            search_term = search.strip()
            if search_term:
                # Use FTS for search
                conditions.append("""
                    id IN (
                        SELECT rowid FROM domains_fts 
                        WHERE domain_name MATCH ?
                    )
                """)
                # FTS5 prefix search
                params.append(f"{search_term}*")
        
        # Include extensions filter
        if extensions:
            placeholders = ",".join(["?" for _ in extensions])
            conditions.append(f"extension IN ({placeholders})")
            params.extend(extensions)
        
        # Exclude extensions filter
        if exclude_extensions:
            placeholders = ",".join(["?" for _ in exclude_extensions])
            conditions.append(f"extension NOT IN ({placeholders})")
            params.extend(exclude_extensions)
        
        # Date filters
        if date_from:
            conditions.append("date_added >= ?")
            params.append(str(date_from))
        
        if date_to:
            conditions.append("date_added <= ?")
            params.append(str(date_to))
        
        # Length filters
        if min_length is not None:
            conditions.append("length >= ?")
            params.append(min_length)
        
        if max_length is not None:
            conditions.append("length <= ?")
            params.append(max_length)
        
        # Number filter
        if has_numbers is not None:
            conditions.append("has_numbers = ?")
            params.append(1 if has_numbers else 0)
        
        # Hyphen filter
        if has_hyphens is not None:
            conditions.append("has_hyphens = ?")
            params.append(1 if has_hyphens else 0)
        
        # Clean only filter
        if clean_only:
            conditions.append("is_clean = 1")
        
        # Build WHERE clause
        where_clause = " AND ".join(conditions) if conditions else "1=1"
        
        # Validate sort column
        valid_sort_columns = ["domain_name", "length", "date_added", "extension", "id"]
        if sort_by not in valid_sort_columns:
            sort_by = "date_added"
        
        # Validate sort order
        sort_order = "DESC" if sort_order.lower() == "desc" else "ASC"
        
        # Count total matching records
        count_sql = f"SELECT COUNT(*) FROM domains WHERE {where_clause}"
        cursor.execute(count_sql, params)
        total_count = cursor.fetchone()[0]
        
        # Get paginated results
        offset = (page - 1) * per_page
        
        query_sql = f"""
            SELECT id, full_domain, domain_name, extension, length,
                   has_numbers, has_hyphens, is_clean, date_added
            FROM domains
            WHERE {where_clause}
            ORDER BY {sort_by} {sort_order}, id DESC
            LIMIT ? OFFSET ?
        """
        
        cursor.execute(query_sql, params + [per_page, offset])
        rows = cursor.fetchall()
        
        domains = []
        for row in rows:
            domains.append({
                "id": row["id"],
                "full_domain": row["full_domain"],
                "domain_name": row["domain_name"],
                "extension": row["extension"],
                "length": row["length"],
                "has_numbers": bool(row["has_numbers"]),
                "has_hyphens": bool(row["has_hyphens"]),
                "is_clean": bool(row["is_clean"]),
                "date_added": row["date_added"]
            })
        
        return domains, total_count


def get_stats() -> Dict[str, Any]:
    """Get database statistics"""
    with get_connection() as conn:
        cursor = conn.cursor()
        
        # Total domains
        cursor.execute("SELECT COUNT(*) FROM domains")
        total_domains = cursor.fetchone()[0]
        
        # Total clean domains
        cursor.execute("SELECT COUNT(*) FROM domains WHERE is_clean = 1")
        total_clean = cursor.fetchone()[0]
        
        # By extension (top 20)
        cursor.execute("""
            SELECT extension, COUNT(*) as count 
            FROM domains 
            GROUP BY extension 
            ORDER BY count DESC 
            LIMIT 20
        """)
        by_extension = {row["extension"]: row["count"] for row in cursor.fetchall()}
        
        # By date (last 30 days)
        cursor.execute("""
            SELECT date_added, COUNT(*) as count 
            FROM domains 
            GROUP BY date_added 
            ORDER BY date_added DESC 
            LIMIT 30
        """)
        by_date = {row["date_added"]: row["count"] for row in cursor.fetchall()}
        
        # Average length
        cursor.execute("SELECT AVG(length) FROM domains")
        avg_length = cursor.fetchone()[0] or 0
        
        # Domains with numbers
        cursor.execute("SELECT COUNT(*) FROM domains WHERE has_numbers = 1")
        with_numbers = cursor.fetchone()[0]
        
        # Domains with hyphens
        cursor.execute("SELECT COUNT(*) FROM domains WHERE has_hyphens = 1")
        with_hyphens = cursor.fetchone()[0]
        
        return {
            "total_domains": total_domains,
            "total_clean": total_clean,
            "by_extension": by_extension,
            "by_date": by_date,
            "avg_length": round(avg_length, 1),
            "with_numbers": with_numbers,
            "with_hyphens": with_hyphens
        }


def get_all_extensions() -> List[Dict[str, Any]]:
    """Get all unique extensions with counts"""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT extension, COUNT(*) as count 
            FROM domains 
            GROUP BY extension 
            ORDER BY count DESC
        """)
        return [{"extension": row["extension"], "count": row["count"]} for row in cursor.fetchall()]


def get_available_dates() -> List[str]:
    """Get all dates that have data"""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT DISTINCT date_added 
            FROM domains 
            ORDER BY date_added DESC
        """)
        return [row["date_added"] for row in cursor.fetchall()]


def domain_exists(full_domain: str) -> bool:
    """Check if a domain already exists"""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT 1 FROM domains WHERE full_domain = ?", (full_domain,))
        return cursor.fetchone() is not None


def fix_multi_part_extensions():
    """
    Fix domain extensions for multi-part TLDs like .co.uk, .co.in
    This updates all domains in the database with correct extension parsing
    """
    from .utils import parse_domain
    
    with get_connection() as conn:
        cursor = conn.cursor()
        
        # Get all unique full_domains
        cursor.execute("SELECT id, full_domain FROM domains")
        rows = cursor.fetchall()
        
        fixed_count = 0
        for row in rows:
            parsed = parse_domain(row["full_domain"])
            if parsed:
                # Update with correct parsing
                cursor.execute("""
                    UPDATE domains 
                    SET domain_name = ?,
                        extension = ?,
                        length = ?
                    WHERE id = ?
                """, (
                    parsed["domain_name"],
                    parsed["extension"],
                    parsed["length"],
                    row["id"]
                ))
                fixed_count += 1
        
        conn.commit()
        return fixed_count


def clear_database():
    """
    Clear all data from the database (domains and import stats)
    Returns count of deleted domains
    """
    with get_connection() as conn:
        cursor = conn.cursor()
        
        # Get count before deletion
        cursor.execute("SELECT COUNT(*) FROM domains")
        count = cursor.fetchone()[0]
        
        # Clear FTS table first
        cursor.execute("DELETE FROM domains_fts")
        
        # Clear main tables
        cursor.execute("DELETE FROM domains")
        cursor.execute("DELETE FROM import_stats")
        
        # Reset auto-increment
        cursor.execute("DELETE FROM sqlite_sequence WHERE name='domains'")
        cursor.execute("DELETE FROM sqlite_sequence WHERE name='import_stats'")
        
        # Vacuum to reclaim space
        conn.commit()
    
    # Vacuum needs to be outside transaction
    conn = sqlite3.connect(get_db_path())
    conn.execute("VACUUM")
    conn.close()
    
    return count


# Initialize database on module import
init_database()

# Initialize checker tables
from .services.checker_service import init_checker_tables
init_checker_tables()
