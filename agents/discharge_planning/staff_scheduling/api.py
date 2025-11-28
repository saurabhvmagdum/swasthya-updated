"""
FastAPI application for Staff Scheduling Agent.

This microservice exposes REST endpoints for optimizing hospital staff schedules
using constraint programming.
"""

from fastapi import FastAPI, HTTPException, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, validator
from typing import List, Dict, Optional, Any
from datetime import datetime
import logging
import sys

from scheduler import StaffScheduler, StaffMember, Shift, ScheduleResult
from config import Config

# Configure logging
logging.basicConfig(
    level=getattr(logging, Config.LOG_LEVEL),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(
    title="Staff Scheduling Agent",
    description="Optimizes hospital staff rosters using constraint programming",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)


# ============================================================================
# Pydantic Models for Request/Response Validation
# ============================================================================

class StaffMemberRequest(BaseModel):
    """Request model for staff member data."""
    id: int = Field(..., description="Unique staff member ID", ge=1)
    name: str = Field(..., description="Staff member name", min_length=1)
    role: str = Field(..., description="Role: 'Nurse' or 'Doctor'")
    max_hours_per_week: int = Field(40, description="Maximum working hours per week", ge=1, le=80)
    
    @validator('role')
    def validate_role(cls, v):
        if v not in ['Nurse', 'Doctor']:
            raise ValueError('Role must be either "Nurse" or "Doctor"')
        return v


class ShiftRequest(BaseModel):
    """Request model for shift data."""
    id: int = Field(..., description="Unique shift ID", ge=1)
    start_time: str = Field(..., description="Shift start time (ISO 8601 format)")
    end_time: str = Field(..., description="Shift end time (ISO 8601 format)")
    required_nurses: int = Field(..., description="Number of nurses required", ge=0)
    required_doctors: int = Field(..., description="Number of doctors required", ge=0)
    
    @validator('start_time', 'end_time')
    def validate_datetime(cls, v):
        try:
            datetime.fromisoformat(v.replace('Z', '+00:00'))
            return v
        except ValueError:
            raise ValueError('Invalid datetime format. Use ISO 8601 format.')


class ScheduleRequest(BaseModel):
    """
    Request model for schedule optimization.
    
    Example:
    {
        "staff": [
            {"id": 1, "name": "Alice", "role": "Nurse"},
            {"id": 2, "name": "Dr. Bob", "role": "Doctor"}
        ],
        "shifts": [
            {
                "id": 1,
                "start_time": "2024-01-01T08:00:00",
                "end_time": "2024-01-01T16:00:00",
                "required_nurses": 2,
                "required_doctors": 1
            }
        ],
        "patient_forecast": {
            "2024-01-01-08": 20,
            "2024-01-01-16": 25
        }
    }
    """
    staff: List[StaffMemberRequest] = Field(..., description="List of available staff members")
    shifts: List[ShiftRequest] = Field(..., description="List of shifts to be filled")
    patient_forecast: Dict[str, int] = Field(
        default_factory=dict,
        description="Forecasted patient counts by time period (format: YYYY-MM-DD-HH)"
    )
    min_rest_hours: Optional[int] = Field(
        Config.MIN_REST_HOURS,
        description="Minimum rest hours between shifts",
        ge=8,
        le=24
    )
    max_solver_time_seconds: Optional[int] = Field(
        Config.MAX_SOLVER_TIME_SECONDS,
        description="Maximum solver runtime in seconds",
        ge=5,
        le=300
    )
    
    @validator('staff')
    def validate_staff_not_empty(cls, v):
        if not v:
            raise ValueError('Staff list cannot be empty')
        return v
    
    @validator('shifts')
    def validate_shifts_not_empty(cls, v):
        if not v:
            raise ValueError('Shifts list cannot be empty')
        return v


class AssignmentResponse(BaseModel):
    """Response model for a single shift assignment."""
    staff_id: int
    staff_name: str
    staff_role: str
    shift_id: int
    shift_start: str
    shift_end: str


class ScheduleResponse(BaseModel):
    """Response model for schedule optimization result."""
    status: str = Field(..., description="Optimization status: OPTIMAL, FEASIBLE, or INFEASIBLE")
    assignments: List[AssignmentResponse] = Field(..., description="List of shift assignments")
    objective_value: Optional[float] = Field(None, description="Objective function value")
    solve_time_seconds: Optional[float] = Field(None, description="Time taken to solve")
    message: Optional[str] = Field(None, description="Additional information or error message")
    total_assignments: int = Field(..., description="Total number of assignments made")


class HealthResponse(BaseModel):
    """Response model for health check."""
    status: str
    service: str
    version: str
    timestamp: str


# ============================================================================
# API Endpoints
# ============================================================================

@app.get("/", response_model=Dict[str, str])
async def root():
    """Root endpoint with service information."""
    return {
        "service": Config.SERVICE_NAME,
        "status": "running",
        "docs": "/docs",
        "health": "/health"
    }


@app.get("/health", response_model=HealthResponse, status_code=status.HTTP_200_OK)
async def health_check():
    """
    Health check endpoint for monitoring and orchestration.
    
    Returns service status and metadata.
    """
    return HealthResponse(
        status="healthy",
        service=Config.SERVICE_NAME,
        version="1.0.0",
        timestamp=datetime.utcnow().isoformat()
    )


@app.post("/schedule", response_model=ScheduleResponse, status_code=status.HTTP_200_OK)
async def optimize_schedule(request: ScheduleRequest):
    """
    Optimize staff schedule based on demand forecast.
    
    This endpoint accepts staff availability, shift requirements, and patient forecasts,
    then uses constraint programming to generate an optimal roster.
    
    **Algorithm**: Google OR-Tools CP-SAT Solver
    
    **Constraints**:
    - Hard: No overlapping shifts, minimum rest time, nurse-to-patient ratios
    - Soft: Balanced workload distribution
    
    **Returns**:
    - OPTIMAL: Best possible solution found and proven
    - FEASIBLE: Valid solution found (may not be optimal due to time limit)
    - INFEASIBLE: No valid solution exists with current constraints
    
    Args:
        request: ScheduleRequest containing staff, shifts, and forecast data
        
    Returns:
        ScheduleResponse with assignments and optimization metadata
        
    Raises:
        HTTPException: If validation fails or internal error occurs
    """
    try:
        logger.info(f"Received schedule request: {len(request.staff)} staff, {len(request.shifts)} shifts")
        
        # Convert request models to domain objects
        staff_members = [
            StaffMember(
                id=s.id,
                name=s.name,
                role=s.role,
                max_hours_per_week=s.max_hours_per_week
            )
            for s in request.staff
        ]
        
        shifts = [
            Shift(
                id=sh.id,
                start_time=datetime.fromisoformat(sh.start_time.replace('Z', '+00:00')),
                end_time=datetime.fromisoformat(sh.end_time.replace('Z', '+00:00')),
                required_nurses=sh.required_nurses,
                required_doctors=sh.required_doctors
            )
            for sh in request.shifts
        ]
        
        # Initialize scheduler
        scheduler = StaffScheduler(
            min_rest_hours=request.min_rest_hours,
            max_solver_time_seconds=request.max_solver_time_seconds
        )
        
        # Run optimization
        logger.info("Starting schedule optimization...")
        result: ScheduleResult = scheduler.optimize_schedule(
            staff=staff_members,
            shifts=shifts,
            patient_forecast=request.patient_forecast
        )
        
        # Handle infeasible case
        if result.status == "INFEASIBLE":
            logger.warning("Schedule optimization returned INFEASIBLE")
            return JSONResponse(
                status_code=status.HTTP_200_OK,  # Still 200, but with INFEASIBLE status
                content={
                    "status": result.status,
                    "assignments": [],
                    "objective_value": None,
                    "solve_time_seconds": result.solve_time_seconds,
                    "message": result.message,
                    "total_assignments": 0
                }
            )
        
        # Convert assignments to response format
        assignments_response = [
            AssignmentResponse(**assignment)
            for assignment in result.assignments
        ]
        
        logger.info(f"Optimization complete: {result.status}, {len(assignments_response)} assignments")
        
        return ScheduleResponse(
            status=result.status,
            assignments=assignments_response,
            objective_value=result.objective_value,
            solve_time_seconds=result.solve_time_seconds,
            message=result.message,
            total_assignments=len(assignments_response)
        )
        
    except ValueError as e:
        logger.error(f"Validation error: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Validation error: {str(e)}"
        )
    
    except Exception as e:
        logger.error(f"Internal error during optimization: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal server error: {str(e)}"
        )


@app.get("/constraints", response_model=Dict[str, Any])
async def get_constraints():
    """
    Get information about scheduling constraints.
    
    Returns documentation about hard and soft constraints used by the optimizer.
    """
    return {
        "hard_constraints": {
            "no_overlapping_shifts": {
                "description": "A staff member cannot work overlapping shifts",
                "type": "feasibility"
            },
            "minimum_rest_time": {
                "description": f"Minimum {Config.MIN_REST_HOURS} hours rest between shifts",
                "type": "legal_requirement",
                "value_hours": Config.MIN_REST_HOURS
            },
            "staffing_requirements": {
                "description": "Each shift must have required number of nurses and doctors",
                "type": "safety_critical"
            },
            "nurse_patient_ratio": {
                "description": "Maintain safe nurse-to-patient ratios based on forecast",
                "type": "safety_critical",
                "default_ratio": "1:4"
            }
        },
        "soft_constraints": {
            "balanced_workload": {
                "description": "Distribute shifts fairly across all staff members",
                "type": "optimization_objective"
            },
            "staff_preferences": {
                "description": "Consider staff shift preferences when possible",
                "type": "quality_of_life"
            }
        },
        "solver_info": {
            "algorithm": "Google OR-Tools CP-SAT",
            "type": "Constraint Programming",
            "max_time_seconds": Config.MAX_SOLVER_TIME_SECONDS
        }
    }


# ============================================================================
# Exception Handlers
# ============================================================================

@app.exception_handler(HTTPException)
async def http_exception_handler(request, exc):
    """Custom handler for HTTP exceptions."""
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": exc.detail,
            "status_code": exc.status_code,
            "timestamp": datetime.utcnow().isoformat()
        }
    )


@app.exception_handler(Exception)
async def general_exception_handler(request, exc):
    """Custom handler for unexpected exceptions."""
    logger.error(f"Unhandled exception: {str(exc)}", exc_info=True)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error": "Internal server error",
            "detail": str(exc),
            "timestamp": datetime.utcnow().isoformat()
        }
    )


# ============================================================================
# Application Startup/Shutdown Events
# ============================================================================

@app.on_event("startup")
async def startup_event():
    """Execute on application startup."""
    logger.info(f"Starting {Config.SERVICE_NAME} on port {Config.SERVICE_PORT}")
    logger.info(f"Minimum rest hours: {Config.MIN_REST_HOURS}")
    logger.info(f"Max solver time: {Config.MAX_SOLVER_TIME_SECONDS}s")
    logger.info("API documentation available at /docs")


@app.on_event("shutdown")
async def shutdown_event():
    """Execute on application shutdown."""
    logger.info(f"Shutting down {Config.SERVICE_NAME}")


# ============================================================================
# Main Entry Point
# ============================================================================

if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(
        "api:app",
        host="0.0.0.0",
        port=Config.SERVICE_PORT,
        reload=False,  # Set to True for development
        log_level=Config.LOG_LEVEL.lower()
    )

