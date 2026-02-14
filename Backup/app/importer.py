"""
CSV Import functionality for Domain Database
- Single file import
- Bulk import
- Progress tracking
"""
import csv
import io
from datetime import date
from typing import Dict, Any, List, Optional, Generator, Callable
from pathlib import Path

from .utils import parse_domain, parse_date_from_filename
from .filters import validate_domain, is_clean_domain
from .database import insert_domains_bulk, save_import_stats


def process_csv_content(
    content: str,
    import_date: date,
    progress_callback: Optional[Callable[[int, int], None]] = None,
    batch_size: int = 1000
) -> Dict[str, Any]:
    """
    Process CSV content and import domains
    
    Args:
        content: CSV file content as string
        import_date: Date to assign to imported domains
        progress_callback: Optional callback function(processed, total) for progress updates
        batch_size: Number of domains to insert per batch
    
    Returns:
        Dictionary with import statistics
    """
    stats = {
        "total_rows": 0,
        "imported": 0,
        "duplicates": 0,
        "blocked_adult": 0,
        "blocked_special": 0,
        "blocked_invalid": 0
    }
    
    # Parse CSV
    lines = content.strip().split('\n')
    
    # Check if first line is header
    first_line = lines[0].strip().lower() if lines else ""
    has_header = first_line in ['domain', 'domains', 'domain name', 'domainname', 'url']
    
    if has_header:
        lines = lines[1:]
    
    total_lines = len(lines)
    stats["total_rows"] = total_lines
    
    # Process in batches
    batch = []
    processed = 0
    
    for line in lines:
        # Parse CSV line (handle potential quotes)
        try:
            reader = csv.reader(io.StringIO(line))
            row = next(reader, None)
            if not row:
                stats["blocked_invalid"] += 1
                processed += 1
                continue
            
            full_domain = row[0].strip().lower()
        except:
            stats["blocked_invalid"] += 1
            processed += 1
            continue
        
        if not full_domain:
            stats["blocked_invalid"] += 1
            processed += 1
            continue
        
        # Validate domain
        is_valid, reason = validate_domain(full_domain)
        
        if not is_valid:
            if reason == "special_chars" or reason == "punycode":
                stats["blocked_special"] += 1
            else:
                stats["blocked_invalid"] += 1
            processed += 1
            continue
        
        # Parse domain info
        parsed = parse_domain(full_domain)
        if not parsed:
            stats["blocked_invalid"] += 1
            processed += 1
            continue
        
        # Check if clean (no adult words)
        is_clean = is_clean_domain(parsed["domain_name"])
        if not is_clean:
            stats["blocked_adult"] += 1
            # Still import but mark as not clean
        
        # Prepare domain record
        domain_record = {
            "full_domain": parsed["full_domain"],
            "domain_name": parsed["domain_name"],
            "extension": parsed["extension"],
            "length": parsed["length"],
            "has_numbers": parsed["has_numbers"],
            "has_hyphens": parsed["has_hyphens"],
            "is_clean": is_clean,
            "date_added": str(import_date)
        }
        
        batch.append(domain_record)
        processed += 1
        
        # Insert batch when full
        if len(batch) >= batch_size:
            inserted, duplicates = insert_domains_bulk(batch)
            stats["imported"] += inserted
            stats["duplicates"] += duplicates
            batch = []
            
            # Progress callback
            if progress_callback:
                progress_callback(processed, total_lines)
    
    # Insert remaining batch
    if batch:
        inserted, duplicates = insert_domains_bulk(batch)
        stats["imported"] += inserted
        stats["duplicates"] += duplicates
    
    # Final progress callback
    if progress_callback:
        progress_callback(processed, total_lines)
    
    return stats


def import_csv_file(
    file_content: str,
    filename: str,
    manual_date: Optional[date] = None
) -> Dict[str, Any]:
    """
    Import a single CSV file
    
    Args:
        file_content: CSV file content as string
        filename: Original filename (used for date detection)
        manual_date: Optional manually specified date
    
    Returns:
        Import result dictionary
    """
    # Determine date
    if manual_date:
        import_date = manual_date
        date_source = "manual"
    else:
        parsed_date, detected_format = parse_date_from_filename(filename)
        if parsed_date:
            import_date = parsed_date
            date_source = f"filename ({detected_format})"
        else:
            # Default to today if no date detected
            import_date = date.today()
            date_source = "default (today)"
    
    # Process CSV
    stats = process_csv_content(file_content, import_date)
    
    # Save import statistics
    save_import_stats({
        "date_imported": str(import_date),
        "filename": filename,
        "total_rows": stats["total_rows"],
        "imported": stats["imported"],
        "duplicates": stats["duplicates"],
        "blocked_adult": stats["blocked_adult"],
        "blocked_special": stats["blocked_special"],
        "blocked_invalid": stats["blocked_invalid"]
    })
    
    return {
        "filename": filename,
        "date": str(import_date),
        "date_source": date_source,
        "total_rows": stats["total_rows"],
        "imported": stats["imported"],
        "duplicates": stats["duplicates"],
        "blocked_adult": stats["blocked_adult"],
        "blocked_special": stats["blocked_special"],
        "blocked_invalid": stats["blocked_invalid"],
        "status": "success"
    }


def import_from_folder(folder_path: Path) -> List[Dict[str, Any]]:
    """
    Import all CSV files from a folder
    
    Args:
        folder_path: Path to folder containing CSV files
    
    Returns:
        List of import results for each file
    """
    results = []
    
    if not folder_path.exists():
        return results
    
    csv_files = list(folder_path.glob("*.csv"))
    
    for csv_file in csv_files:
        try:
            with open(csv_file, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()
            
            result = import_csv_file(content, csv_file.name)
            results.append(result)
        except Exception as e:
            results.append({
                "filename": csv_file.name,
                "status": "error",
                "error_message": str(e)
            })
    
    return results


def validate_csv_preview(content: str, max_rows: int = 10) -> Dict[str, Any]:
    """
    Validate CSV and return preview
    
    Args:
        content: CSV content
        max_rows: Maximum rows to preview
    
    Returns:
        Preview information
    """
    lines = content.strip().split('\n')
    
    # Check header
    first_line = lines[0].strip().lower() if lines else ""
    has_header = first_line in ['domain', 'domains', 'domain name', 'domainname', 'url']
    
    data_lines = lines[1:] if has_header else lines
    total_rows = len(data_lines)
    
    # Sample domains
    sample_domains = []
    for line in data_lines[:max_rows]:
        try:
            reader = csv.reader(io.StringIO(line))
            row = next(reader, None)
            if row and row[0].strip():
                sample_domains.append(row[0].strip())
        except:
            pass
    
    return {
        "has_header": has_header,
        "total_rows": total_rows,
        "sample_domains": sample_domains
    }
