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
import os
from datetime import datetime
import uuid

from ebom_validator import BOM, BOMLine, Config, validate

app = FastAPI(
    title="EBOM Validator API",
    description="Validates Teamcenter EBOM structures for data integrity issues",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    # Comma-separated list; defaults to the local dashboard only.
    allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:5173,http://localhost:3000").split(","),
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─────────────────────────────────────────────
# Configuration
# ─────────────────────────────────────────────
# Read from the environment (see .env.example). Never commit real credentials.
TC_BASE_URL = os.getenv("TC_BASE_URL", "http://your-teamcenter-server:4000/tc")
TC_USERNAME = os.getenv("TC_USERNAME", "")
TC_PASSWORD = os.getenv("TC_PASSWORD", "")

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
# Validation Logic — delegated to the ebom-validator package
# ─────────────────────────────────────────────
def parts_to_bom(parts: List[Dict]) -> BOM:
    """Convert fetched/mock parts into an ebom_validator BOM.

    Mock data carries a level but no parent, so parents are derived from
    levels in file order, the same way indented PLM exports are handled.
    """
    lines: List[BOMLine] = []
    stack: Dict[int, str] = {}
    for idx, part in enumerate(parts, start=1):
        level = part.get("level")
        parent = part.get("parent_id")
        if parent is None and level is not None:
            # mock data marks orphans explicitly; give them a dangling parent
            parent = "UNKNOWN-PARENT" if part.get("is_orphan") else stack.get(level - 1)
            stack[level] = part["item_id"]
        lines.append(BOMLine(
            item_id=part["item_id"],
            name=part.get("name"),
            parent_id=parent,
            release_status=part.get("release_status"),
            has_design=part.get("has_design"),
            level=level,
            row=idx,
        ))
    return BOM(lines=lines, source="teamcenter",
               present_fields=frozenset({"name", "parent_id", "release_status", "has_design"}))


def select_rules(request: "ValidationRequest") -> Config:
    disabled = set()
    if not request.check_release_states:
        disabled |= {"EBOM020", "EBOM021", "EBOM022"}
    if not request.check_missing_designs:
        disabled.add("EBOM013")
    if not request.check_orphans:
        disabled.add("EBOM002")
    return Config(disabled_rules=disabled)


async def run_validation(job_id: str, request: ValidationRequest):
    """Run full EBOM validation and store results."""
    start_time = datetime.now()

    try:
        # Get TC session
        token = await get_tc_session_token()

        # Fetch BOM structure
        parts = await get_bom_structure(request.item_id, request.revision, token)

        # Run all checks via the ebom-validator rule engine
        report = validate(parts_to_bom(parts), select_rules(request))
        all_issues = [
            BOMIssue(
                severity=i.severity.value,
                issue_type=i.rule_name.upper().replace("-", "_"),
                item_id=i.item_id,
                item_name=next((p.get("name", "") for p in parts if p["item_id"] == i.item_id), ""),
                description=i.message,
                recommendation=i.recommendation,
            )
            for i in report.issues
        ]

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

        validation_results[job_id] = result.model_dump()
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
