"""
Serper.dev API Service
For checking Google index status of domains
"""
import os
import httpx
from typing import Dict, Any
from pathlib import Path

# Load environment variables
from dotenv import load_dotenv

# Load .env from project root
env_path = Path(__file__).resolve().parent.parent.parent / '.env'
load_dotenv(env_path)

SERPER_API_KEY = os.getenv("SERPER_API_KEY")
SERPER_API_URL = "https://google.serper.dev/search"


async def check_google_index(domain: str) -> Dict[str, Any]:
    """
    Check if domain is indexed in Google using site: query
    
    Returns:
        {
            "domain": "example.com",
            "is_indexed": True/False,
            "indexed_pages": 45,
            "homepage_indexed": True/False,
            "homepage_url": "https://example.com/" or None,
            "error": None or "error message"
        }
    """
    if not SERPER_API_KEY:
        return {
            "domain": domain,
            "is_indexed": None,
            "indexed_pages": 0,
            "homepage_indexed": None,
            "homepage_url": None,
            "error": "SERPER_API_KEY not configured"
        }
    
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                SERPER_API_URL,
                headers={
                    "X-API-KEY": SERPER_API_KEY,
                    "Content-Type": "application/json"
                },
                json={
                    "q": f"site:{domain}",
                    "num": 10
                }
            )
            
            if response.status_code != 200:
                return {
                    "domain": domain,
                    "is_indexed": None,
                    "indexed_pages": 0,
                    "homepage_indexed": None,
                    "homepage_url": None,
                    "error": f"API error: {response.status_code}"
                }
            
            data = response.json()
            
            # Get organic results
            organic = data.get("organic", [])
            
            # Check total results - first try searchInformation, else count organic
            search_info = data.get("searchInformation", {})
            total_results = search_info.get("totalResults", 0)
            
            # Convert to int if string
            if isinstance(total_results, str):
                total_results = int(total_results) if total_results.isdigit() else 0
            
            # If searchInformation not available, use organic count as minimum
            if total_results == 0 and len(organic) > 0:
                total_results = len(organic)
            
            # If no organic results, domain is not indexed
            if len(organic) == 0:
                return {
                    "domain": domain,
                    "is_indexed": False,
                    "indexed_pages": 0,
                    "homepage_indexed": False,
                    "homepage_url": None,
                    "error": None
                }
            
            # Check if EXACT homepage is indexed
            homepage_indexed, homepage_url = _check_homepage(domain, organic)
            
            return {
                "domain": domain,
                "is_indexed": True,
                "indexed_pages": total_results,
                "homepage_indexed": homepage_indexed,
                "homepage_url": homepage_url,
                "error": None
            }
            
    except httpx.TimeoutException:
        return {
            "domain": domain,
            "is_indexed": None,
            "indexed_pages": 0,
            "homepage_indexed": None,
            "homepage_url": None,
            "error": "Request timeout"
        }
    except Exception as e:
        return {
            "domain": domain,
            "is_indexed": None,
            "indexed_pages": 0,
            "homepage_indexed": None,
            "homepage_url": None,
            "error": str(e)
        }


def _check_homepage(domain: str, organic_results: list) -> tuple:
    """
    Check if EXACT homepage URL is in indexed results
    
    Only these URLs count as homepage indexed:
    - https://example.com/
    - https://www.example.com/
    - http://example.com/
    - http://www.example.com/
    
    NOT counted as homepage indexed:
    - https://www.example.com/somepage (different page)
    - https://subdomain.example.com/ (subdomain)
    
    Returns: (is_homepage_indexed: bool, homepage_url: str or None)
    """
    # Clean domain (remove www if present)
    clean_domain = domain.lower().replace("www.", "")
    
    # Only EXACT homepage patterns count
    homepage_patterns = [
        f"https://{clean_domain}",
        f"https://{clean_domain}/",
        f"http://{clean_domain}",
        f"http://{clean_domain}/",
        f"https://www.{clean_domain}",
        f"https://www.{clean_domain}/",
        f"http://www.{clean_domain}",
        f"http://www.{clean_domain}/",
    ]
    
    for result in organic_results:
        url = result.get("link", "").lower().rstrip("/")
        for pattern in homepage_patterns:
            if url == pattern.lower().rstrip("/"):
                return True, result.get("link")
    
    # No exact homepage found
    return False, None
