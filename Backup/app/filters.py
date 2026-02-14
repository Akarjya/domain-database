"""
Filters for domain validation
- Adult words filter
- Special character filter
- Domain validation
"""
import re
from pathlib import Path
from typing import Set, Tuple

# Load adult words from file
BASE_DIR = Path(__file__).resolve().parent.parent
WORDLIST_PATH = BASE_DIR / "wordlists" / "adult_words.txt"

# Cache for blocked words
_blocked_words_cache: Set[str] = set()


def load_blocked_words() -> Set[str]:
    """Load blocked words from file"""
    global _blocked_words_cache
    
    if _blocked_words_cache:
        return _blocked_words_cache
    
    words = set()
    
    if WORDLIST_PATH.exists():
        with open(WORDLIST_PATH, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip().lower()
                # Skip empty lines and comments
                if line and not line.startswith('#'):
                    words.add(line)
    
    _blocked_words_cache = words
    return words


def reload_blocked_words() -> Set[str]:
    """Force reload blocked words from file"""
    global _blocked_words_cache
    _blocked_words_cache = set()
    return load_blocked_words()


def is_clean_domain(domain_name: str) -> bool:
    """
    Check if domain name is clean (no adult/blocked words)
    
    Args:
        domain_name: Domain name without extension (e.g., "example")
    
    Returns:
        True if clean, False if contains blocked word
    """
    blocked_words = load_blocked_words()
    domain_lower = domain_name.lower()
    
    for word in blocked_words:
        if word in domain_lower:
            return False
    
    return True


def has_valid_characters(domain_name: str) -> bool:
    """
    Check if domain has only valid characters
    Valid: a-z, 0-9, hyphen (-)
    
    Args:
        domain_name: Domain name without extension
    
    Returns:
        True if valid, False if contains invalid characters
    """
    # Only allow lowercase letters, numbers, and hyphens
    pattern = r'^[a-z0-9-]+$'
    return bool(re.match(pattern, domain_name.lower()))


def is_punycode(domain: str) -> bool:
    """
    Check if domain is punycode (internationalized domain)
    
    Args:
        domain: Full domain or domain name
    
    Returns:
        True if punycode domain
    """
    return domain.lower().startswith('xn--')


def validate_domain(full_domain: str, min_length: int = 1, max_length: int = 63) -> Tuple[bool, str]:
    """
    Validate a domain for import
    
    Handles multi-part TLDs like .co.uk, .co.in, .com.au
    Also handles third-level domains like .co.com, .sa.com
    
    Args:
        full_domain: Full domain with extension (e.g., "example.com", "example.co.uk")
        min_length: Minimum domain name length
        max_length: Maximum domain name length
    
    Returns:
        Tuple of (is_valid, reason)
    """
    if not full_domain or not isinstance(full_domain, str):
        return False, "empty"
    
    full_domain = full_domain.strip().lower()
    
    # Must have at least one dot
    if '.' not in full_domain:
        return False, "no_extension"
    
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
        return False, "invalid_format"
    
    # Determine domain_name based on multi-part TLD detection
    if len(parts) >= 3:
        second_last = parts[-2]
        last = parts[-1]
        is_country_code = len(last) == 2
        
        if second_last in KNOWN_SLDS and is_country_code:
            # Multi-part country TLD like .co.uk, .com.au
            # Domain name is just the first part
            domain_name = parts[0]
        else:
            # Not a standard multi-part TLD (like .co.com, .sa.com)
            # Domain name is just the first part, rest is extension
            domain_name = parts[0]
    else:
        # Simple domain like example.com
        domain_name = parts[0]
    
    if not domain_name:
        return False, "empty_name"
    
    # Check domain name length
    if len(domain_name) < min_length:
        return False, "too_short"
    
    if len(domain_name) > max_length:
        return False, "too_long"
    
    # Check for valid characters (domain_name should not have dots now)
    if not has_valid_characters(domain_name):
        return False, "special_chars"
    
    # Check for punycode
    if is_punycode(domain_name):
        return False, "punycode"
    
    # Domain name can't start or end with hyphen
    if domain_name.startswith('-') or domain_name.endswith('-'):
        return False, "invalid_hyphen"
    
    # Domain can't have consecutive hyphens (except punycode which we already blocked)
    if '--' in domain_name and not domain_name.startswith('xn--'):
        return False, "consecutive_hyphens"
    
    return True, "valid"


def contains_numbers(domain_name: str) -> bool:
    """Check if domain contains numbers"""
    return bool(re.search(r'\d', domain_name))


def contains_hyphens(domain_name: str) -> bool:
    """Check if domain contains hyphens"""
    return '-' in domain_name


def get_word_count(domain_name: str) -> int:
    """
    Estimate word count in domain name
    Split by hyphens and common patterns
    """
    # Replace hyphens with spaces
    text = domain_name.replace('-', ' ')
    
    # Split camelCase (rough estimation)
    # This won't be perfect but gives an idea
    words = text.split()
    
    return max(1, len(words))
