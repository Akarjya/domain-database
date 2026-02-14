"""
Utility functions for Domain Database
- Date parsing from filename
- Domain parsing
"""
import re
from datetime import datetime, date
from typing import Optional, Dict, Any, Tuple
from dateutil import parser as date_parser


def parse_date_from_filename(filename: str) -> Tuple[Optional[date], Optional[str]]:
    """
    Extract date from filename
    
    Supported formats:
    - "10th Feb 2026.csv" → 2026-02-10
    - "10 Feb 2026.csv" → 2026-02-10
    - "10-02-2026.csv" → 2026-02-10
    - "2026-02-10.csv" → 2026-02-10
    - "February 10, 2026.csv" → 2026-02-10
    - "10_Feb_2026.csv" → 2026-02-10
    
    Args:
        filename: Filename (with or without .csv extension)
    
    Returns:
        Tuple of (parsed_date, detected_format) or (None, None) if not detected
    """
    # Remove extension
    name = filename
    if name.lower().endswith('.csv'):
        name = name[:-4]
    
    # Clean up the name
    name = name.strip()
    
    # Try different patterns
    
    # Pattern 1: "10th Feb 2026" or "10 Feb 2026"
    pattern1 = r'(\d{1,2})(?:st|nd|rd|th)?\s*([A-Za-z]+)\s*(\d{4})'
    match = re.search(pattern1, name, re.IGNORECASE)
    if match:
        day, month, year = match.groups()
        try:
            date_str = f"{day} {month} {year}"
            parsed = date_parser.parse(date_str)
            return parsed.date(), f"{day} {month} {year}"
        except:
            pass
    
    # Pattern 2: "2026-02-10" (ISO format)
    pattern2 = r'(\d{4})-(\d{2})-(\d{2})'
    match = re.search(pattern2, name)
    if match:
        year, month, day = match.groups()
        try:
            return date(int(year), int(month), int(day)), f"{year}-{month}-{day}"
        except:
            pass
    
    # Pattern 3: "10-02-2026" (DD-MM-YYYY)
    pattern3 = r'(\d{2})-(\d{2})-(\d{4})'
    match = re.search(pattern3, name)
    if match:
        day, month, year = match.groups()
        try:
            return date(int(year), int(month), int(day)), f"{day}-{month}-{year}"
        except:
            pass
    
    # Pattern 4: "10_02_2026" or "10.02.2026"
    pattern4 = r'(\d{2})[_.](\d{2})[_.](\d{4})'
    match = re.search(pattern4, name)
    if match:
        day, month, year = match.groups()
        try:
            return date(int(year), int(month), int(day)), f"{day}_{month}_{year}"
        except:
            pass
    
    # Pattern 5: "February 10, 2026"
    pattern5 = r'([A-Za-z]+)\s+(\d{1,2}),?\s+(\d{4})'
    match = re.search(pattern5, name, re.IGNORECASE)
    if match:
        month, day, year = match.groups()
        try:
            date_str = f"{month} {day}, {year}"
            parsed = date_parser.parse(date_str)
            return parsed.date(), f"{month} {day}, {year}"
        except:
            pass
    
    # Try generic date parser as fallback
    try:
        parsed = date_parser.parse(name, fuzzy=True)
        return parsed.date(), name
    except:
        pass
    
    return None, None


def parse_domain(full_domain: str) -> Optional[Dict[str, Any]]:
    """
    Parse a domain string and extract all information
    
    Handles multi-part TLDs like:
    - .co.uk, .co.in, .co.nz, .co.kr (country-code second-level domains)
    - .com.au, .com.br, .com.mx
    - .org.uk, .net.uk, .gov.in, .edu.au
    
    Also handles third-level private domains like:
    - .co.com, .sa.com (private domain services)
    
    Args:
        full_domain: Full domain with extension (e.g., "example.com", "example.co.uk")
    
    Returns:
        Dictionary with parsed domain info or None if invalid
    """
    if not full_domain or not isinstance(full_domain, str):
        return None
    
    full_domain = full_domain.strip().lower()
    
    # Must have at least one dot
    if '.' not in full_domain:
        return None
    
    # Known second-level domain prefixes that form multi-part TLDs with country codes
    KNOWN_SLDS = {
        'co', 'com', 'net', 'org', 'gov', 'edu', 'ac', 'mil',
        'ltd', 'plc', 'sch', 'nhs', 'police', 'mod',
        'ne', 'or', 'go', 'ad', 'ed', 'gv', 'nt',
        'gen', 'res', 'ind', 'firm', 'store', 'web', 'info',
        'biz', 'nom', 'name', 'pro', 'asn', 'id', 'conf'
    }
    
    # Split into parts
    parts = full_domain.split('.')
    
    if len(parts) < 2:
        return None
    
    # Determine extension based on parts
    if len(parts) >= 3:
        second_last = parts[-2]
        last = parts[-1]
        
        # Check if it's a proper multi-part country-code TLD
        # Must be: SLD + 2-letter country code (like .co.uk, .com.au)
        is_country_code = len(last) == 2
        
        if second_last in KNOWN_SLDS and is_country_code:
            # Multi-part country TLD like .co.uk, .com.au
            extension = f".{second_last}.{last}"
            domain_name = parts[0]  # Only first part is the domain name
        else:
            # Not a standard multi-part TLD
            # Treat first part as domain name, rest as extension
            # e.g., aviator.co.com -> domain_name='aviator', extension='.co.com'
            domain_name = parts[0]
            extension = '.' + '.'.join(parts[1:])
    else:
        # Simple domain like example.com
        domain_name = parts[0]
        extension = f".{parts[1]}"
    
    if not domain_name or not extension:
        return None
    
    return {
        "full_domain": full_domain,
        "domain_name": domain_name,
        "extension": extension,
        "length": len(domain_name),
        "has_numbers": bool(re.search(r'\d', domain_name)),
        "has_hyphens": '-' in domain_name
    }


def format_number(num: int) -> str:
    """Format number with commas for display"""
    return f"{num:,}"


def format_date(d: date) -> str:
    """Format date for display"""
    return d.strftime("%d %b %Y")


def sanitize_filename(filename: str) -> str:
    """Sanitize filename for safe storage"""
    # Remove path separators
    filename = filename.replace('/', '_').replace('\\', '_')
    # Remove other problematic characters
    filename = re.sub(r'[<>:"|?*]', '_', filename)
    return filename


def parse_extensions_string(extensions_str: str) -> list:
    """
    Parse comma-separated extensions string
    
    Args:
        extensions_str: e.g., ".com,.net,.org" or "com,net,org"
    
    Returns:
        List of extensions with dots (e.g., [".com", ".net", ".org"])
    """
    if not extensions_str:
        return []
    
    extensions = []
    for ext in extensions_str.split(','):
        ext = ext.strip().lower()
        if ext:
            if not ext.startswith('.'):
                ext = f".{ext}"
            extensions.append(ext)
    
    return extensions
