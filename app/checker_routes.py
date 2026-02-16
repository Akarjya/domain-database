"""
Domain Checker API Routes
Optimized for high-speed concurrent Google Index checking
"""
import asyncio
from typing import List
from fastapi import APIRouter, BackgroundTasks, Body, Query, HTTPException
from fastapi.responses import StreamingResponse
import csv
import io
from datetime import datetime

from .services.checker_service import DomainChecker, get_checker_connection
from .services.serper_service import check_google_index

router = APIRouter(prefix="/api/checker", tags=["Domain Checker"])

# ============== Configuration ==============
# Serper allows 50 requests/sec, we use 25 concurrent to be safe
MAX_CONCURRENT_REQUESTS = 25


# ============== Background Task Functions ==============

async def check_domain_with_semaphore(semaphore: asyncio.Semaphore, item: dict, checker: DomainChecker, job_id: str, progress_counter: dict):
    """Check a single domain with semaphore for rate limiting"""
    async with semaphore:
        try:
            result = await check_google_index(item["domain"])
            checker.update_index_result(item["id"], result)
            
            # Update progress counter
            progress_counter["completed"] += 1
            
            # Update job progress every 10 domains (to reduce DB writes)
            if progress_counter["completed"] % 10 == 0 or progress_counter["completed"] == progress_counter["total"]:
                checker.update_job_progress(job_id)
                print(f"[Job {job_id[:8]}] Progress: {progress_counter['completed']}/{progress_counter['total']}")
            
        except Exception as e:
            print(f"[Job {job_id[:8]}] Error checking {item['domain']}: {str(e)}")


async def process_domain_check_job(job_id: str):
    """Background task to process domain checking with concurrent requests"""
    conn = get_checker_connection()
    checker = DomainChecker(conn)
    
    try:
        # Update job status
        checker.mark_job_status(job_id, "processing")
        
        # ========== Google Index Check (Concurrent) ==========
        print(f"[Job {job_id[:8]}] Starting Google Index Check (Concurrent mode: {MAX_CONCURRENT_REQUESTS} parallel)")
        
        pending = checker.get_pending_domains(job_id, step=1)
        total = len(pending)
        
        if total == 0:
            print(f"[Job {job_id[:8]}] No domains to check")
            checker.mark_job_status(job_id, "completed")
            return
        
        print(f"[Job {job_id[:8]}] Checking {total} domains...")
        
        # Create semaphore for rate limiting
        semaphore = asyncio.Semaphore(MAX_CONCURRENT_REQUESTS)
        
        # Progress counter (shared across tasks)
        progress_counter = {"completed": 0, "total": total}
        
        # Create tasks for all domains
        tasks = [
            check_domain_with_semaphore(semaphore, item, checker, job_id, progress_counter)
            for item in pending
        ]
        
        # Execute all tasks concurrently
        start_time = datetime.now()
        await asyncio.gather(*tasks)
        end_time = datetime.now()
        
        # Calculate speed
        duration = (end_time - start_time).total_seconds()
        speed = total / duration if duration > 0 else 0
        
        print(f"[Job {job_id[:8]}] Completed {total} domains in {duration:.1f}s ({speed:.1f} domains/sec)")
        
        # Final progress update
        checker.update_job_progress(job_id)
        
        # Mark job as completed
        checker.mark_job_status(job_id, "completed")
        
        print(f"[Job {job_id[:8]}] Job completed!")
        
    except Exception as e:
        print(f"[Job {job_id[:8]}] Error: {str(e)}")
        import traceback
        traceback.print_exc()
        checker.mark_job_status(job_id, "error")
    
    finally:
        conn.close()


# ============== API Endpoints ==============

@router.post("/start")
async def start_domain_check(
    background_tasks: BackgroundTasks,
    domains: List[str] = Body(..., embed=True, description="List of domains to check")
):
    """
    Start a new domain checking job
    
    - Accepts list of domains
    - Returns job_id for tracking progress
    - Uses concurrent processing for speed (25 parallel requests)
    """
    # Validate input
    if not domains:
        raise HTTPException(status_code=400, detail="No domains provided")
    
    # Clean and deduplicate domains
    clean_domains = []
    seen = set()
    
    for d in domains:
        # Clean domain
        domain = d.strip().lower()
        domain = domain.replace("http://", "").replace("https://", "")
        domain = domain.split("/")[0]  # Remove path
        domain = domain.split("?")[0]  # Remove query string
        
        # Skip empty or invalid
        if not domain or "." not in domain:
            continue
        
        # Skip duplicates
        if domain in seen:
            continue
        
        seen.add(domain)
        clean_domains.append(domain)
    
    if not clean_domains:
        raise HTTPException(status_code=400, detail="No valid domains provided")
    
    # Limit to 500 domains per job (for safety)
    if len(clean_domains) > 500:
        clean_domains = clean_domains[:500]
    
    # Create job
    conn = get_checker_connection()
    checker = DomainChecker(conn)
    job_id = checker.create_job(clean_domains)
    conn.close()
    
    print(f"[Job {job_id[:8]}] Created with {len(clean_domains)} domains")
    
    # Start background processing
    background_tasks.add_task(process_domain_check_job, job_id)
    
    return {
        "success": True,
        "data": {
            "job_id": job_id,
            "total_domains": len(clean_domains),
            "message": f"Processing started ({MAX_CONCURRENT_REQUESTS} concurrent requests)"
        }
    }


@router.get("/status/{job_id}")
async def get_job_status(job_id: str):
    """Get current status and progress of a checking job"""
    conn = get_checker_connection()
    checker = DomainChecker(conn)
    status = checker.get_job_status(job_id)
    conn.close()
    
    if not status:
        raise HTTPException(status_code=404, detail="Job not found")
    
    return {
        "success": True,
        "data": status
    }


@router.get("/results/{job_id}")
async def get_job_results(
    job_id: str,
    result_type: str = Query("homepage_indexed", description="Type: homepage_indexed, all")
):
    """Get results of a checking job (only homepage indexed domains)"""
    conn = get_checker_connection()
    checker = DomainChecker(conn)
    
    status = checker.get_job_status(job_id)
    if not status:
        conn.close()
        raise HTTPException(status_code=404, detail="Job not found")
    
    results = checker.get_results(job_id, result_type)
    conn.close()
    
    return {
        "success": True,
        "data": {
            "job_id": job_id,
            "result_type": result_type,
            "count": len(results),
            "results": results
        }
    }


@router.get("/export/{job_id}")
async def export_job_results(
    job_id: str,
    result_type: str = Query("homepage_indexed", description="Type: homepage_indexed, all")
):
    """Export job results as CSV"""
    conn = get_checker_connection()
    checker = DomainChecker(conn)
    
    status = checker.get_job_status(job_id)
    if not status:
        conn.close()
        raise HTTPException(status_code=404, detail="Job not found")
    
    results = checker.get_results(job_id, result_type)
    conn.close()
    
    # Generate CSV
    output = io.StringIO()
    writer = csv.writer(output)
    
    # Header (simplified - no availability columns)
    writer.writerow(["Domain", "Indexed Pages", "Homepage Indexed", "Wayback URL"])
    
    # Data
    for r in results:
        wayback_url = f"https://web.archive.org/web/*/{r['domain']}"
        writer.writerow([
            r["domain"],
            r["indexed_pages"],
            "Yes" if r["homepage_indexed"] else "No",
            wayback_url
        ])
    
    output.seek(0)
    
    filename = f"homepage_indexed_domains_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )


@router.get("/history")
async def get_job_history(
    limit: int = Query(10, ge=1, le=50)
):
    """Get recent checking job history"""
    conn = get_checker_connection()
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT * FROM checker_jobs 
        ORDER BY created_at DESC 
        LIMIT ?
    ''', (limit,))
    
    jobs = []
    for row in cursor.fetchall():
        jobs.append({
            "job_id": row["id"],
            "status": row["status"],
            "total_domains": row["total_domains"],
            "indexed": row["indexed_count"],
            "homepage_indexed": row["homepage_indexed_count"],
            "created_at": row["created_at"],
            "completed_at": row["completed_at"]
        })
    
    conn.close()
    
    return {
        "success": True,
        "data": jobs
    }


@router.get("/config")
async def get_checker_config():
    """Get checker configuration status"""
    return {
        "success": True,
        "data": {
            "serper_configured": True,
            "max_concurrent": MAX_CONCURRENT_REQUESTS
        }
    }
