"""
EBOM Validator - Backend API
Validates Teamcenter EBOM structures for data integrity issues.
Author: Venu Garlapati
"""

from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
import httpx
import asyncio
import json
from datetime import datetime
import uuid

app = FastAPI(
    title="EBOM Validator API",
    description="Validates Teamcenter EBOM structures for data integrity issues",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─────────────────────────────────────────────
# Configuration
# ─────────────────────────────────────────────
TC_BASE_URL = "http://your-teamcenter-server:4000/tc"
TC_USERNAME = "infodba"
TC_PASSWORD = "infodba"

# In-memory store for demo (replace with Azure SQL / PostgreSQL in production)
validation_results: Dict[str, Any] = {}
audit_history: List[Dict] = []


# ─────────────────────────────────────────────
# Models
# ─────────────────────────────────────────────
class ValidationRequest(BaseModel):
    item_id: str
    revision: Optional[str] = "A"
    depth: Optional[int] = 10
    check_orphans: Optional[bool] = True
    check_release_states: Optional[bool] = True
    check_missing_designs: Optional[bool] = True


class BOMIssue(BaseModel):
    severity: str  # "ERROR" | "WARNING" | "INFO"
    issue_type: str
    item_id: str
    item_name: str
    description: str
    recommendation: str


class ValidationResult(BaseModel):
    job_id: str
    item_id: str
    status: str  # "RUNNING" | "COMPLETED" | "FAILED"
    total_parts: int
    issues_found: int
    errors: int
    warnings: int
    issues: List[BOMIssue]
    duration_seconds: float
    timestamp: str


# ─────────────────────────────────────────────
# Teamcenter REST API Client
# ─────────────────────────────────────────────
async def get_tc_session_token() -> str:
    """Authenticate with Teamcenter and return session token."""
    async with httpx.AsyncClient() as client:
        try:
            response = await client.post(
                f"{TC_BASE_URL}/ApiRoot/login",
                json={
                    "credentials": {
                        "user": TC_USERNAME,
                        "password": TC_PASSWORD,
                        "group": "",
                        "role": "",
                        "locale": "en_US",
                        "stringResourceFileUrl": ""
                    }
                },
                timeout=30.0
            )
            response.raise_for_status()
            return response.json().get("ServiceData", {}).get("sessionInfo", {}).get("sessionDiscriminator", "")
        except Exception:
            # Return mock token for demo mode
            return "DEMO_SESSION_TOKEN"


async def get_bom_structure(item_id: str, revision: str, token: str) -> List[Dict]:
    """
    Fetch BOM structure from Teamcenter.
    Returns list of BOM lines with part data.
    """
    async with httpx.AsyncClient() as client:
        try:
            response = await client.post(
                f"{TC_BASE_URL}/Core/2011-06-15/DataManagement/getProperties",
                headers={"Cookie": f"tc_sessionid={token}"},
                json={
                    "objects": [{"uid": f"ITEM:{item_id}_{revision}"}],
                    "attributes": ["item_id", "object_name", "release_status_list", "IMAN_master_form"]
                },
                timeout=30.0
            )
            response.raise_for_status()
            return response.json().get("modelObjects", [])
        except Exception:
            # Return mock BOM data for demo mode
            return generate_mock_bom(item_id)


def generate_mock_bom(root_item_id: str) -> List[Dict]:
    """Generate realistic mock BOM data for demonstration."""
    mock_parts = [
        {"item_id": root_item_id, "name": f"Assembly-{root_item_id}", "type": "ItemRevision",
         "release_status": "Released", "has_design": True, "level": 0},
        {"item_id": f"{root_item_id}-001", "name": "Engine Block", "type": "ItemRevision",
         "release_status": "Released", "has_design": True, "level": 1},
        {"item_id": f"{root_item_id}-002", "name": "Transmission Unit", "type": "ItemRevision",
         "release_status": "In Work", "has_design": True, "level": 1},
        {"item_id": f"{root_item_id}-003", "name": "Fuel System", "type": "ItemRevision",
         "release_status": "Released", "has_design": False, "level": 1},  # Missing design
        {"item_id": f"{root_item_id}-004", "name": "Exhaust System", "type": "ItemRevision",
         "release_status": "Released", "has_design": True, "level": 1},
        {"item_id": f"{root_item_id}-005", "name": "Cooling System", "type": "ItemRevision",
         "release_status": "Obsolete", "has_design": True, "level": 1},  # Obsolete
        {"item_id": f"{root_item_id}-006", "name": "Brake Assembly", "type": "ItemRevision",
         "release_status": "Released", "has_design": True, "level": 2},
        {"item_id": f"{root_item_id}-007", "name": "Orphaned Component", "type": "ItemRevision",
         "release_status": "Released", "has_design": True, "level": 2, "is_orphan": True},
        {"item_id": f"{root_item_id}-008", "name": "Suspension Mount", "type": "ItemRevision",
         "release_status": "In Review", "has_design": True, "level": 2},
        {"item_id": f"{root_item_id}-009", "name": "Steering Column", "type": "ItemRevision",
         "release_status": "Released", "has_design": True, "level": 2},
        {"item_id": f"{root_item_id}-010", "name": "Dashboard Module", "type": "ItemRevision",
         "release_status": "Released", "has_design": False, "level": 2},  # Missing design
    ]
    return mock_parts


# ─────────────────────────────────────────────
# Validation Logic
# ─────────────────────────────────────────────
def check_release_states(parts: List[Dict]) -> List[BOMIssue]:
    """Check for incorrect or incomplete release states."""
    issues = []
    invalid_states = ["In Work", "Obsolete"]

    for part in parts:
        if part.get("release_status") in invalid_states:
            severity = "ERROR" if part["release_status"] == "Obsolete" else "WARNING"
            issues.append(BOMIssue(
                severity=severity,
                issue_type="INVALID_RELEASE_STATE",
                item_id=part["item_id"],
                item_name=part["name"],
                description=f"Part has release state '{part['release_status']}' which is not valid for production BOM",
                recommendation=f"Review part {part['item_id']} and update release status to 'Released' or remove from BOM"
            ))
    return issues


def check_missing_designs(parts: List[Dict]) -> List[BOMIssue]:
    """Check for parts missing associated design/CAD datasets."""
    issues = []
    for part in parts:
        if not part.get("has_design", True):
            issues.append(BOMIssue(
                severity="ERROR",
                issue_type="MISSING_DESIGN",
                item_id=part["item_id"],
                item_name=part["name"],
                description=f"Part '{part['name']}' has no associated CAD design dataset",
                recommendation=f"Attach a CAD design file (NX, CATIA, etc.) to item {part['item_id']} before release"
            ))
    return issues


def check_orphaned_parts(parts: List[Dict]) -> List[BOMIssue]:
    """Check for orphaned components with no parent relationship."""
    issues = []
    for part in parts:
        if part.get("is_orphan"):
            issues.append(BOMIssue(
                severity="WARNING",
                issue_type="ORPHANED_COMPONENT",
                item_id=part["item_id"],
                item_name=part["name"],
                description=f"Component '{part['name']}' appears to be orphaned with no valid parent BOM line",
                recommendation=f"Verify BOM structure for {part['item_id']} — either attach to correct parent or remove"
            ))
    return issues


async def run_validation(job_id: str, request: ValidationRequest):
    """Run full EBOM validation and store results."""
    start_time = datetime.now()

    try:
        # Get TC session
        token = await get_tc_session_token()

        # Fetch BOM structure
        parts = await get_bom_structure(request.item_id, request.revision, token)

        # Run all checks
        all_issues = []
        if request.check_release_states:
            all_issues.extend(check_release_states(parts))
        if request.check_missing_designs:
            all_issues.extend(check_missing_designs(parts))
        if request.check_orphans:
            all_issues.extend(check_orphaned_parts(parts))

        duration = (datetime.now() - start_time).total_seconds()

        result = ValidationResult(
            job_id=job_id,
            item_id=request.item_id,
            status="COMPLETED",
            total_parts=len(parts),
            issues_found=len(all_issues),
            errors=len([i for i in all_issues if i.severity == "ERROR"]),
            warnings=len([i for i in all_issues if i.severity == "WARNING"]),
            issues=all_issues,
            duration_seconds=round(duration, 2),
            timestamp=datetime.now().isoformat()
        )

        validation_results[job_id] = result.dict()
        audit_history.append({
            "job_id": job_id,
            "item_id": request.item_id,
            "timestamp": result.timestamp,
            "total_parts": result.total_parts,
            "issues_found": result.issues_found,
            "status": "COMPLETED"
        })

    except Exception as e:
        validation_results[job_id] = {
            "job_id": job_id,
            "status": "FAILED",
            "error": str(e),
            "timestamp": datetime.now().isoformat()
        }


# ─────────────────────────────────────────────
# API Routes
# ─────────────────────────────────────────────
@app.get("/")
async def root():
    return {"message": "EBOM Validator API", "version": "1.0.0", "status": "running"}


@app.post("/api/validate", response_model=Dict)
async def start_validation(request: ValidationRequest, background_tasks: BackgroundTasks):
    """Start a new EBOM validation job."""
    job_id = str(uuid.uuid4())
    validation_results[job_id] = {
        "job_id": job_id,
        "status": "RUNNING",
        "item_id": request.item_id,
        "timestamp": datetime.now().isoformat()
    }
    background_tasks.add_task(run_validation, job_id, request)
    return {"job_id": job_id, "status": "RUNNING", "message": "Validation started"}


@app.get("/api/validate/{job_id}")
async def get_validation_result(job_id: str):
    """Get validation result by job ID."""
    if job_id not in validation_results:
        raise HTTPException(status_code=404, detail="Job not found")
    return validation_results[job_id]


@app.get("/api/history")
async def get_audit_history():
    """Get validation audit history."""
    return {"history": audit_history[-50:]}


@app.get("/api/stats")
async def get_stats():
    """Get overall validation statistics."""
    total = len(audit_history)
    if total == 0:
        return {"total_validations": 0, "avg_issues": 0, "avg_duration": 0}

    completed = [r for r in validation_results.values() if r.get("status") == "COMPLETED"]
    avg_issues = sum(r.get("issues_found", 0) for r in completed) / max(len(completed), 1)

    return {
        "total_validations": total,
        "total_issues_found": sum(r.get("issues_found", 0) for r in completed),
        "avg_issues_per_validation": round(avg_issues, 1),
        "validations_completed": len(completed)
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
