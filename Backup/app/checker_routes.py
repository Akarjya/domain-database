"""
Domain Checker API Routes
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
from .services.namecheap_service import check_availability, is_namecheap_configured

router = APIRouter(prefix="/api/checker", tags=["Domain Checker"])


# ============== Background Task Functions ==============

async def process_domain_check_job(job_id: str):
    """Background task to process domain checking"""
    conn = get_checker_connection()
    checker = DomainChecker(conn)
    
    try:
        # Update job status
        checker.mark_job_status(job_id, "processing")
        
        # ========== STEP 1: Google Index Check ==========
        print(f"[Job {job_id[:8]}] Starting Step 1: Google Index Check")
        
        pending = checker.get_pending_domains(job_id, step=1)
        total = len(pending)
        
        for i, item in enumerate(pending):
            print(f"[Job {job_id[:8]}] Checking: {item['domain']} ({i+1}/{total})")
            
            # Check Google index
            result = await check_google_index(item["domain"])
            
            # Update result
            checker.update_index_result(item["id"], result)
            
            # Update progress
            checker.update_job_progress(job_id)
            
            # Small delay to avoid rate limiting (0.3 seconds)
            await asyncio.sleep(0.3)
        
        print(f"[Job {job_id[:8]}] Step 1 completed")
        
        # ========== STEP 2: Availability Check (if Namecheap configured) ==========
        if is_namecheap_configured():
            print(f"[Job {job_id[:8]}] Starting Step 2: Availability Check")
            
            # Get domains that passed step 1 (homepage indexed)
            pending_step2 = checker.get_pending_domains(job_id, step=2)
            
            # Process in batches of 50 (Namecheap limit)
            batch_size = 50
            for i in range(0, len(pending_step2), batch_size):
                batch = pending_step2[i:i + batch_size]
                domains = [item["domain"] for item in batch]
                
                print(f"[Job {job_id[:8]}] Checking availability batch: {len(domains)} domains")
                
                # Check availability
                results = await check_availability(domains)
                
                # Update results
                for result in results:
                    checker.update_availability_result(result["domain"], job_id, result)
                
                # Update progress
                checker.update_job_progress(job_id)
                
                # Small delay between batches
                await asyncio.sleep(1)
            
            print(f"[Job {job_id[:8]}] Step 2 completed")
        else:
            print(f"[Job {job_id[:8]}] Skipping Step 2 (Namecheap not configured)")
            # Mark homepage indexed domains as completed without availability check
            checker.mark_step1_domains_complete(job_id)
        
        # Mark job as completed
        checker.mark_job_status(job_id, "completed")
        checker.update_job_progress(job_id)
        
        print(f"[Job {job_id[:8]}] Job completed!")
        
    except Exception as e:
        print(f"[Job {job_id[:8]}] Error: {str(e)}")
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
            "message": "Processing started"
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
    result_type: str = Query("available", description="Type: available, no_homepage, homepage_indexed, all")
):
    """Get results of a checking job"""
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
    result_type: str = Query("available", description="Type: available, no_homepage, homepage_indexed")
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
    
    # Header
    writer.writerow(["Domain", "Indexed Pages", "Homepage Indexed", "Available", "Premium"])
    
    # Data
    for r in results:
        writer.writerow([
            r["domain"],
            r["indexed_pages"],
            "Yes" if r["homepage_indexed"] else "No",
            "Yes" if r["is_available"] else ("No" if r["is_available"] is False else "N/A"),
            "Yes" if r["is_premium"] else ("No" if r["is_premium"] is False else "N/A")
        ])
    
    output.seek(0)
    
    filename = f"{result_type}_domains_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    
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
            "available": row["available_count"],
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
            "serper_configured": True,  # We have API key
            "namecheap_configured": is_namecheap_configured()
        }
    }
