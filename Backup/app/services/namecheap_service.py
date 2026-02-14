"""
Namecheap API Service
For checking domain availability

Note: Namecheap API requires:
- Account with $50+ balance OR 20+ registered domains
- IP whitelisting
- API access enabled in account settings
"""
import os
import httpx
import xml.etree.ElementTree as ET
from typing import List, Dict, Any
from pathlib import Path

# Load environment variables
from dotenv import load_dotenv

env_path = Path(__file__).resolve().parent.parent.parent / '.env'
load_dotenv(env_path)

NAMECHEAP_API_USER = os.getenv("NAMECHEAP_API_USER")
NAMECHEAP_API_KEY = os.getenv("NAMECHEAP_API_KEY")
NAMECHEAP_CLIENT_IP = os.getenv("NAMECHEAP_CLIENT_IP")
NAMECHEAP_SANDBOX = os.getenv("NAMECHEAP_SANDBOX", "true").lower() == "true"

# API URLs
SANDBOX_URL = "https://api.sandbox.namecheap.com/xml.response"
PRODUCTION_URL = "https://api.namecheap.com/xml.response"


def is_namecheap_configured() -> bool:
    """Check if Namecheap API is configured"""
    return all([NAMECHEAP_API_USER, NAMECHEAP_API_KEY, NAMECHEAP_CLIENT_IP])


async def check_availability(domains: List[str]) -> List[Dict[str, Any]]:
    """
    Check availability of multiple domains (max 50 per request)
    
    Returns list of:
        {
            "domain": "example.com",
            "is_available": True/False/None,
            "is_premium": True/False/None,
            "error": None or "error message"
        }
    """
    # If Namecheap not configured, return None values (skip availability check)
    if not is_namecheap_configured():
        return [{
            "domain": d,
            "is_available": None,
            "is_premium": None,
            "error": "Namecheap API not configured"
        } for d in domains]
    
    # Namecheap allows max 50 domains per request
    if len(domains) > 50:
        domains = domains[:50]
    
    api_url = SANDBOX_URL if NAMECHEAP_SANDBOX else PRODUCTION_URL
    
    params = {
        "ApiUser": NAMECHEAP_API_USER,
        "ApiKey": NAMECHEAP_API_KEY,
        "UserName": NAMECHEAP_API_USER,
        "ClientIp": NAMECHEAP_CLIENT_IP,
        "Command": "namecheap.domains.check",
        "DomainList": ",".join(domains)
    }
    
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(api_url, params=params)
            
            if response.status_code != 200:
                return [{
                    "domain": d,
                    "is_available": None,
                    "is_premium": None,
                    "error": f"API error: {response.status_code}"
                } for d in domains]
            
            # Parse XML response
            return _parse_availability_response(response.text, domains)
            
    except httpx.TimeoutException:
        return [{
            "domain": d,
            "is_available": None,
            "is_premium": None,
            "error": "Request timeout"
        } for d in domains]
    except Exception as e:
        return [{
            "domain": d,
            "is_available": None,
            "is_premium": None,
            "error": str(e)
        } for d in domains]


def _parse_availability_response(xml_text: str, domains: List[str]) -> List[Dict[str, Any]]:
    """Parse Namecheap XML response"""
    results = []
    
    # Define namespace
    ns = {'nc': 'http://api.namecheap.com/xml.response'}
    
    try:
        root = ET.fromstring(xml_text)
        
        # Check for errors
        status = root.get("Status", "")
        if status != "OK":
            errors = root.findall(".//nc:Error", ns)
            if not errors:
                errors = root.findall(".//Error")  # fallback without namespace
            error_msg = errors[0].text if errors else "Unknown API error"
            return [{
                "domain": d,
                "is_available": None,
                "is_premium": None,
                "error": error_msg
            } for d in domains]
        
        # Parse domain check results - try with namespace first, then without
        domain_results = root.findall(".//nc:DomainCheckResult", ns)
        if not domain_results:
            domain_results = root.findall(".//DomainCheckResult")  # fallback
        
        for result in domain_results:
            domain = result.get("Domain", "").lower()
            available = result.get("Available", "false").lower() == "true"
            is_premium = result.get("IsPremiumName", "false").lower() == "true"
            
            results.append({
                "domain": domain,
                "is_available": available,
                "is_premium": is_premium,
                "error": None
            })
        
        # Add any domains that weren't in response
        returned_domains = [r["domain"] for r in results]
        for domain in domains:
            if domain.lower() not in returned_domains:
                results.append({
                    "domain": domain,
                    "is_available": None,
                    "is_premium": None,
                    "error": "Not in API response"
                })
        
        return results
        
    except ET.ParseError as e:
        return [{
            "domain": d,
            "is_available": None,
            "is_premium": None,
            "error": f"XML parse error: {str(e)}"
        } for d in domains]
