"""
Domain Database - FastAPI Application
Main entry point with all API endpoints
"""
import io
import os
import csv
import secrets
import hashlib
from datetime import date, datetime
from typing import Optional, List
from pathlib import Path

from fastapi import FastAPI, Request, UploadFile, File, Form, Query, HTTPException
from fastapi.responses import HTMLResponse, StreamingResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.base import BaseHTTPMiddleware
from dotenv import load_dotenv

from .database import (
    search_domains, 
    get_stats, 
    get_all_extensions,
    get_available_dates,
    init_database,
    fix_multi_part_extensions,
    clear_database
)
from .importer import import_csv_file, validate_csv_preview
from .utils import parse_date_from_filename, parse_extensions_string, format_number
from .filters import reload_blocked_words

# Import checker routes
from .checker_routes import router as checker_router

# Load environment variables
load_dotenv()

# ============== Environment Variables Validation ==============
# These variables MUST be set in production (ServerAvatar)

DASHBOARD_PASSWORD = os.getenv("DASHBOARD_PASSWORD")
if not DASHBOARD_PASSWORD:
    raise ValueError(
        "❌ DASHBOARD_PASSWORD environment variable is required!\n"
        "Set it in ServerAvatar: Application → Environment Variables"
    )

# SECRET_KEY for session signing - generate if not provided (but recommend setting it)
SECRET_KEY = os.getenv("SECRET_KEY")
if not SECRET_KEY:
    SECRET_KEY = secrets.token_hex(32)
    print("⚠️  WARNING: SECRET_KEY not set. Generated random key. Sessions will reset on restart.")
    print("   For production, set SECRET_KEY in ServerAvatar environment variables.")

def generate_auth_token(password: str) -> str:
    """Generate authentication token from password"""
    return hashlib.sha256(f"{password}:{SECRET_KEY}".encode()).hexdigest()

def verify_auth_token(token: str) -> bool:
    """Verify authentication token"""
    expected = generate_auth_token(DASHBOARD_PASSWORD)
    return token == expected

# Initialize FastAPI app
app = FastAPI(
    title="Domain Database",
    description="Search and filter dropped domains",
    version="1.0.0"
)

# Setup paths
BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"
TEMPLATES_DIR = BASE_DIR / "templates"
DATA_DIR = BASE_DIR / "data"
IMPORTS_DIR = DATA_DIR / "imports"

# Create directories if they don't exist
STATIC_DIR.mkdir(parents=True, exist_ok=True)
(STATIC_DIR / "js").mkdir(parents=True, exist_ok=True)
(STATIC_DIR / "css").mkdir(parents=True, exist_ok=True)
TEMPLATES_DIR.mkdir(parents=True, exist_ok=True)
IMPORTS_DIR.mkdir(parents=True, exist_ok=True)

# Mount static files
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

# Setup templates
templates = Jinja2Templates(directory=TEMPLATES_DIR)

# Add custom template functions
templates.env.globals["format_number"] = format_number

# Include checker routes
app.include_router(checker_router)


# ============== Authentication ==============

# Routes that don't require authentication
PUBLIC_ROUTES = ["/login", "/api/health"]

class AuthMiddleware(BaseHTTPMiddleware):
    """Middleware to check authentication for all routes"""
    
    async def dispatch(self, request: Request, call_next):
        # Allow public routes
        if any(request.url.path.startswith(route) for route in PUBLIC_ROUTES):
            return await call_next(request)
        
        # Allow static files
        if request.url.path.startswith("/static"):
            return await call_next(request)
        
        # Check authentication cookie
        auth_token = request.cookies.get("auth_token")
        
        if not auth_token or not verify_auth_token(auth_token):
            # Redirect to login for HTML requests
            if "text/html" in request.headers.get("accept", ""):
                return RedirectResponse(url="/login", status_code=302)
            # Return 401 for API requests
            return JSONResponse(
                status_code=401,
                content={"success": False, "error": "Authentication required"}
            )
        
        return await call_next(request)

# Add authentication middleware
app.add_middleware(AuthMiddleware)


# ============== Login/Logout Routes ==============

@app.get("/login", response_class=HTMLResponse)
async def login_page(request: Request, error: Optional[str] = None):
    """Login page"""
    # If already authenticated, redirect to home
    auth_token = request.cookies.get("auth_token")
    if auth_token and verify_auth_token(auth_token):
        return RedirectResponse(url="/", status_code=302)
    
    return templates.TemplateResponse("login.html", {
        "request": request,
        "error": error
    })


@app.post("/login")
async def login(request: Request, password: str = Form(...)):
    """Process login"""
    if password == DASHBOARD_PASSWORD:
        # Generate auth token and set cookie
        token = generate_auth_token(password)
        response = RedirectResponse(url="/", status_code=302)
        response.set_cookie(
            key="auth_token",
            value=token,
            httponly=True,
            max_age=86400 * 7,  # 7 days
            samesite="lax"
        )
        return response
    else:
        # Invalid password
        return templates.TemplateResponse("login.html", {
            "request": request,
            "error": "Invalid password"
        })


@app.get("/logout")
async def logout():
    """Logout and clear session"""
    response = RedirectResponse(url="/login", status_code=302)
    response.delete_cookie("auth_token")
    return response


# ============== Web Routes ==============

@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    """Main dashboard page"""
    return templates.TemplateResponse("index.html", {"request": request})


@app.get("/domain-checker", response_class=HTMLResponse)
async def domain_checker_page(request: Request):
    """Domain Checker sub-page"""
    return templates.TemplateResponse("domain_checker.html", {"request": request})


# ============== API Routes ==============

@app.get("/api/domains")
async def api_search_domains(
    search: Optional[str] = Query(None, description="Search keyword"),
    extensions: Optional[str] = Query(None, description="Comma-separated extensions to include (.com,.net)"),
    exclude_extensions: Optional[str] = Query(None, description="Comma-separated extensions to exclude (.xyz,.ru)"),
    date_from: Optional[str] = Query(None, description="Start date (YYYY-MM-DD)"),
    date_to: Optional[str] = Query(None, description="End date (YYYY-MM-DD)"),
    min_length: Optional[int] = Query(None, ge=1, le=100, description="Minimum domain length"),
    max_length: Optional[int] = Query(None, ge=1, le=100, description="Maximum domain length"),
    has_numbers: Optional[bool] = Query(None, description="Filter by numbers"),
    has_hyphens: Optional[bool] = Query(None, description="Filter by hyphens"),
    clean_only: bool = Query(True, description="Only clean domains"),
    sort_by: str = Query("date_added", description="Sort column"),
    sort_order: str = Query("desc", description="Sort order (asc/desc)"),
    page: int = Query(1, ge=1, description="Page number"),
    per_page: int = Query(100, ge=1, le=500, description="Results per page")
):
    """Search domains with filters"""
    try:
        # Parse extensions
        ext_list = parse_extensions_string(extensions) if extensions else None
        exclude_ext_list = parse_extensions_string(exclude_extensions) if exclude_extensions else None
        
        # Parse dates
        date_from_parsed = None
        date_to_parsed = None
        
        if date_from:
            try:
                date_from_parsed = datetime.strptime(date_from, "%Y-%m-%d").date()
            except:
                pass
        
        if date_to:
            try:
                date_to_parsed = datetime.strptime(date_to, "%Y-%m-%d").date()
            except:
                pass
        
        # Search
        domains, total = search_domains(
            search=search,
            extensions=ext_list,
            exclude_extensions=exclude_ext_list,
            date_from=date_from_parsed,
            date_to=date_to_parsed,
            min_length=min_length,
            max_length=max_length,
            has_numbers=has_numbers,
            has_hyphens=has_hyphens,
            clean_only=clean_only,
            sort_by=sort_by,
            sort_order=sort_order,
            page=page,
            per_page=per_page
        )
        
        total_pages = (total + per_page - 1) // per_page if per_page > 0 else 0
        
        return {
            "success": True,
            "data": {
                "domains": domains,
                "total": total,
                "page": page,
                "per_page": per_page,
                "total_pages": total_pages
            }
        }
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"success": False, "error": str(e)}
        )


@app.post("/api/import")
async def api_import_csv(
    file: UploadFile = File(..., description="CSV file to import"),
    import_date: Optional[str] = Form(None, description="Import date (YYYY-MM-DD)")
):
    """Import a single CSV file"""
    try:
        # Read file content
        content = await file.read()
        content_str = content.decode('utf-8', errors='ignore')
        
        # Parse manual date if provided
        manual_date = None
        if import_date:
            try:
                manual_date = datetime.strptime(import_date, "%Y-%m-%d").date()
            except:
                pass
        
        # Import
        result = import_csv_file(content_str, file.filename, manual_date)
        
        return {
            "success": True,
            "data": result
        }
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"success": False, "error": str(e)}
        )


@app.post("/api/import/bulk")
async def api_import_bulk(
    files: List[UploadFile] = File(..., description="CSV files to import"),
    dates: Optional[str] = Form(None, description="JSON mapping of filename to date")
):
    """Import multiple CSV files"""
    import json
    
    try:
        # Parse dates mapping
        dates_map = {}
        if dates:
            try:
                dates_map = json.loads(dates)
            except:
                pass
        
        results = []
        total_imported = 0
        
        for file in files:
            try:
                content = await file.read()
                content_str = content.decode('utf-8', errors='ignore')
                
                # Get manual date for this file
                manual_date = None
                if file.filename in dates_map:
                    try:
                        manual_date = datetime.strptime(dates_map[file.filename], "%Y-%m-%d").date()
                    except:
                        pass
                
                result = import_csv_file(content_str, file.filename, manual_date)
                results.append(result)
                total_imported += result.get("imported", 0)
            except Exception as e:
                results.append({
                    "filename": file.filename,
                    "status": "error",
                    "error_message": str(e)
                })
        
        successful = sum(1 for r in results if r.get("status") == "success")
        
        return {
            "success": True,
            "data": {
                "total_files": len(files),
                "successful": successful,
                "failed": len(files) - successful,
                "total_imported": total_imported,
                "results": results
            }
        }
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"success": False, "error": str(e)}
        )


@app.get("/api/import/parse-date")
async def api_parse_date(filename: str = Query(..., description="Filename to parse")):
    """Parse date from filename"""
    parsed_date, detected_format = parse_date_from_filename(filename)
    
    return {
        "success": True,
        "data": {
            "detected": parsed_date is not None,
            "date": str(parsed_date) if parsed_date else None,
            "format": detected_format
        }
    }


@app.get("/api/export")
async def api_export_csv(
    search: Optional[str] = Query(None),
    extensions: Optional[str] = Query(None),
    exclude_extensions: Optional[str] = Query(None),
    date_from: Optional[str] = Query(None),
    date_to: Optional[str] = Query(None),
    min_length: Optional[int] = Query(None, ge=1, le=100),
    max_length: Optional[int] = Query(None, ge=1, le=100),
    has_numbers: Optional[bool] = Query(None),
    has_hyphens: Optional[bool] = Query(None),
    clean_only: bool = Query(True),
    sort_by: str = Query("date_added"),
    sort_order: str = Query("desc"),
    max_rows: int = Query(10000, le=50000, description="Maximum rows to export")
):
    """Export filtered domains to CSV"""
    try:
        # Parse filters
        ext_list = parse_extensions_string(extensions) if extensions else None
        exclude_ext_list = parse_extensions_string(exclude_extensions) if exclude_extensions else None
        
        date_from_parsed = None
        date_to_parsed = None
        
        if date_from:
            try:
                date_from_parsed = datetime.strptime(date_from, "%Y-%m-%d").date()
            except:
                pass
        
        if date_to:
            try:
                date_to_parsed = datetime.strptime(date_to, "%Y-%m-%d").date()
            except:
                pass
        
        # Get domains (limit to max_rows)
        domains, total = search_domains(
            search=search,
            extensions=ext_list,
            exclude_extensions=exclude_ext_list,
            date_from=date_from_parsed,
            date_to=date_to_parsed,
            min_length=min_length,
            max_length=max_length,
            has_numbers=has_numbers,
            has_hyphens=has_hyphens,
            clean_only=clean_only,
            sort_by=sort_by,
            sort_order=sort_order,
            page=1,
            per_page=max_rows
        )
        
        # Generate CSV
        output = io.StringIO()
        writer = csv.writer(output)
        
        # Header
        writer.writerow(["Domain", "Extension", "Length", "Date Added", "Has Numbers", "Has Hyphens"])
        
        # Data
        for domain in domains:
            writer.writerow([
                domain["full_domain"],
                domain["extension"],
                domain["length"],
                domain["date_added"],
                "Yes" if domain["has_numbers"] else "No",
                "Yes" if domain["has_hyphens"] else "No"
            ])
        
        # Return as streaming response
        output.seek(0)
        
        filename = f"domains_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        
        return StreamingResponse(
            iter([output.getvalue()]),
            media_type="text/csv",
            headers={"Content-Disposition": f"attachment; filename={filename}"}
        )
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"success": False, "error": str(e)}
        )


@app.get("/api/stats")
async def api_stats():
    """Get database statistics"""
    try:
        stats = get_stats()
        return {
            "success": True,
            "data": stats
        }
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"success": False, "error": str(e)}
        )


@app.get("/api/extensions")
async def api_extensions():
    """Get all extensions with counts"""
    try:
        extensions = get_all_extensions()
        return {
            "success": True,
            "data": extensions
        }
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"success": False, "error": str(e)}
        )


@app.get("/api/dates")
async def api_dates():
    """Get all available dates"""
    try:
        dates = get_available_dates()
        return {
            "success": True,
            "data": dates
        }
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"success": False, "error": str(e)}
        )


@app.post("/api/reload-wordlist")
async def api_reload_wordlist():
    """Reload the blocked words list"""
    try:
        words = reload_blocked_words()
        return {
            "success": True,
            "data": {
                "words_loaded": len(words)
            }
        }
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"success": False, "error": str(e)}
        )


@app.post("/api/fix-extensions")
async def api_fix_extensions():
    """
    Fix multi-part TLD extensions in existing domains
    Updates .co.uk, .co.in, .com.au style extensions
    """
    try:
        fixed_count = fix_multi_part_extensions()
        return {
            "success": True,
            "data": {
                "domains_fixed": fixed_count,
                "message": f"Fixed extensions for {fixed_count} domains"
            }
        }
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"success": False, "error": str(e)}
        )


@app.post("/api/clear-database")
async def api_clear_database():
    """
    Clear all data from the database
    WARNING: This deletes all domains and import stats!
    """
    try:
        deleted_count = clear_database()
        return {
            "success": True,
            "data": {
                "deleted_domains": deleted_count,
                "message": f"Database cleared. Deleted {deleted_count} domains."
            }
        }
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"success": False, "error": str(e)}
        )


# ============== Startup Event ==============

@app.on_event("startup")
async def startup_event():
    """Initialize on startup"""
    print("=" * 50)
    print("Domain Database Starting...")
    print(f"Database: {DATA_DIR / 'domains.db'}")
    print(f"Static Files: {STATIC_DIR}")
    print(f"Templates: {TEMPLATES_DIR}")
    print("=" * 50)
    
    # Ensure database is initialized
    init_database()


# ============== Health Check ==============

@app.get("/api/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "ok", "timestamp": datetime.now().isoformat()}
