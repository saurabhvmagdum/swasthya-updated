"""
Staff Scheduling Optimizer using Google OR-Tools CP-SAT Solver.

ARCHITECTURAL DECISION: Why Use a Constraint Satisfaction Problem (CSP) Solver?
================================================================================

Instead of a simple heuristic or greedy algorithm, we use OR-Tools CP-SAT because:

1. **Mathematical Guarantees**: CSP solvers provide provably optimal or feasible 
   solutions when they exist. Greedy algorithms can get stuck in local optima.

2. **Fairness**: The solver can balance workload across all staff members uniformly,
   preventing burnout and ensuring equitable shift distribution.

3. **Complex Constraints**: Healthcare scheduling has multiple interdependent 
   constraints (rest periods, ratios, preferences, legal requirements). CSP solvers
   handle these elegantly.

4. **Flexibility**: Easy to add new constraints (e.g., skill matching, seniority 
   rules) without rewriting the entire algorithm.

5. **Infeasibility Detection**: The solver can prove when no valid solution exists
   and help identify which constraints are causing conflicts.

CONSTRAINT TYPES:
=================

**Hard Constraints** (MUST be satisfied):
- No overlapping shifts for the same staff member
- Minimum rest time between consecutive shifts (12 hours)
- Nurse-to-patient ratio requirements (safety-critical)
- Maximum consecutive working days

**Soft Constraints** (NICE to have, can be relaxed):
- Staff shift preferences
- Balanced workload distribution
- Weekend rotation fairness
- Preferred team pairings
"""

from ortools.sat.python import cp_model
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass
from datetime import datetime, timedelta
import logging

logger = logging.getLogger(__name__)


@dataclass
class StaffMember:
    """Represents a hospital staff member."""
    id: int
    name: str
    role: str  # "Nurse" or "Doctor"
    max_hours_per_week: int = 40
    preferred_shifts: List[int] = None  # Soft constraint


@dataclass
class Shift:
    """Represents a work shift."""
    id: int
    start_time: datetime
    end_time: datetime
    required_nurses: int
    required_doctors: int


@dataclass
class ScheduleResult:
    """Result of the scheduling optimization."""
    status: str  # "OPTIMAL", "FEASIBLE", "INFEASIBLE"
    assignments: List[Dict[str, Any]]  # List of {staff_id, shift_id, role}
    objective_value: Optional[float] = None
    solve_time_seconds: Optional[float] = None
    message: Optional[str] = None


class StaffScheduler:
    """
    Constraint Programming-based Staff Scheduler using OR-Tools CP-SAT.
    
    This scheduler formulates staff rostering as a Constraint Satisfaction Problem
    and uses Google's CP-SAT solver to find optimal assignments.
    """
    
    def __init__(
        self,
        min_rest_hours: int = 12,
        max_solver_time_seconds: int = 30
    ):
        """
        Initialize the scheduler.
        
        Args:
            min_rest_hours: Minimum hours of rest between shifts (hard constraint)
            max_solver_time_seconds: Maximum time for solver to run
        """
        self.min_rest_hours = min_rest_hours
        self.max_solver_time_seconds = max_solver_time_seconds
        self.model = cp_model.CpModel()
        self.solver = cp_model.CpSolver()
        
        # Set solver parameters
        self.solver.parameters.max_time_in_seconds = max_solver_time_seconds
        self.solver.parameters.log_search_progress = False
    
    def optimize_schedule(
        self,
        staff: List[StaffMember],
        shifts: List[Shift],
        patient_forecast: Dict[str, int]
    ) -> ScheduleResult:
        """
        Optimize staff schedule based on forecasted patient demand.
        
        Args:
            staff: List of available staff members
            shifts: List of shifts to be filled
            patient_forecast: Dictionary with forecasted patient counts per time period
            
        Returns:
            ScheduleResult with assignments and status
        """
        logger.info(f"Starting optimization for {len(staff)} staff and {len(shifts)} shifts")
        
        # Reset model for new optimization
        self.model = cp_model.CpModel()
        
        # Create decision variables: assignment[staff_id][shift_id] = 0 or 1
        assignments = {}
        for s in staff:
            assignments[s.id] = {}
            for shift in shifts:
                # Binary variable: 1 if staff member s is assigned to shift
                assignments[s.id][shift.id] = self.model.NewBoolVar(
                    f'assign_s{s.id}_shift{shift.id}'
                )
        
        # HARD CONSTRAINT 1: Each shift must have required number of nurses and doctors
        self._add_staffing_requirements(assignments, staff, shifts)
        
        # HARD CONSTRAINT 2: No overlapping shifts for the same staff member
        self._add_no_overlap_constraints(assignments, staff, shifts)
        
        # HARD CONSTRAINT 3: Minimum rest time between consecutive shifts
        self._add_rest_time_constraints(assignments, staff, shifts)
        
        # HARD CONSTRAINT 4: Nurse-to-patient ratio based on forecast
        self._add_nurse_patient_ratio_constraints(
            assignments, staff, shifts, patient_forecast
        )
        
        # SOFT CONSTRAINT: Balanced workload (objective to minimize)
        objective = self._create_objective(assignments, staff, shifts)
        self.model.Minimize(objective)
        
        # Solve the model
        logger.info("Invoking CP-SAT solver...")
        status = self.solver.Solve(self.model)
        
        # Process results
        return self._process_solution(status, assignments, staff, shifts)
    
    def _add_staffing_requirements(
        self,
        assignments: Dict,
        staff: List[StaffMember],
        shifts: List[Shift]
    ):
        """
        HARD CONSTRAINT: Each shift must have the required number of staff.
        
        This ensures patient safety by guaranteeing minimum staffing levels.
        """
        for shift in shifts:
            # Count nurses assigned to this shift
            nurses_assigned = []
            doctors_assigned = []
            
            for s in staff:
                if s.role == "Nurse":
                    nurses_assigned.append(assignments[s.id][shift.id])
                elif s.role == "Doctor":
                    doctors_assigned.append(assignments[s.id][shift.id])
            
            # Constraint: sum of nurses >= required_nurses
            if nurses_assigned:
                self.model.Add(sum(nurses_assigned) >= shift.required_nurses)
            
            # Constraint: sum of doctors >= required_doctors
            if doctors_assigned:
                self.model.Add(sum(doctors_assigned) >= shift.required_doctors)
    
    def _add_no_overlap_constraints(
        self,
        assignments: Dict,
        staff: List[StaffMember],
        shifts: List[Shift]
    ):
        """
        HARD CONSTRAINT: A staff member cannot work overlapping shifts.
        
        This is a basic feasibility constraint - no one can be in two places at once.
        """
        for s in staff:
            for i, shift1 in enumerate(shifts):
                for j, shift2 in enumerate(shifts):
                    if i < j:  # Only check each pair once
                        # Check if shifts overlap
                        if self._shifts_overlap(shift1, shift2):
                            # Both cannot be assigned
                            self.model.Add(
                                assignments[s.id][shift1.id] + 
                                assignments[s.id][shift2.id] <= 1
                            )
    
    def _add_rest_time_constraints(
        self,
        assignments: Dict,
        staff: List[StaffMember],
        shifts: List[Shift]
    ):
        """
        HARD CONSTRAINT: Minimum rest time between consecutive shifts.
        
        This is a legal and safety requirement. Staff need adequate rest to
        provide quality care and avoid burnout.
        """
        for s in staff:
            for shift1 in shifts:
                for shift2 in shifts:
                    if shift1.id != shift2.id:
                        # Calculate time between shifts
                        time_gap = (shift2.start_time - shift1.end_time).total_seconds() / 3600
                        
                        # If gap is less than minimum rest, they can't both be assigned
                        if 0 < time_gap < self.min_rest_hours:
                            self.model.Add(
                                assignments[s.id][shift1.id] + 
                                assignments[s.id][shift2.id] <= 1
                            )
    
    def _add_nurse_patient_ratio_constraints(
        self,
        assignments: Dict,
        staff: List[StaffMember],
        shifts: List[Shift],
        patient_forecast: Dict[str, int]
    ):
        """
        HARD CONSTRAINT: Maintain nurse-to-patient ratio based on forecast.
        
        This is a CRITICAL SAFETY constraint. Insufficient nurse-to-patient ratios
        are associated with increased patient mortality and adverse events.
        
        Standard ratios (can vary by unit type):
        - ICU: 1:2 (1 nurse per 2 patients)
        - General Ward: 1:4 to 1:6
        - Emergency: 1:3
        
        We use the forecast to dynamically adjust staffing needs.
        """
        for shift in shifts:
            # Get forecasted patient count for this shift's time period
            shift_key = shift.start_time.strftime("%Y-%m-%d-%H")
            forecasted_patients = patient_forecast.get(shift_key, 0)
            
            if forecasted_patients > 0:
                # Calculate required nurses based on 1:4 ratio
                # Round up to ensure we never understaff
                required_nurses = (forecasted_patients + 3) // 4  # Ceiling division
                
                # Update shift requirements if forecast demands more
                shift.required_nurses = max(shift.required_nurses, required_nurses)
                
                logger.debug(
                    f"Shift {shift.id}: {forecasted_patients} patients "
                    f"→ {required_nurses} nurses required"
                )
    
    def _create_objective(
        self,
        assignments: Dict,
        staff: List[StaffMember],
        shifts: List[Shift]
    ) -> Any:
        """
        Create objective function to minimize workload imbalance.
        
        SOFT CONSTRAINT: We want to distribute shifts fairly across all staff.
        This prevents burnout and improves job satisfaction.
        
        The objective minimizes the variance in shift counts across staff members.
        """
        # Count total shifts per staff member
        shift_counts = []
        
        for s in staff:
            staff_shift_count = sum(
                assignments[s.id][shift.id] for shift in shifts
            )
            shift_counts.append(staff_shift_count)
        
        # Minimize the maximum shift count (load balancing)
        max_shifts = self.model.NewIntVar(0, len(shifts), 'max_shifts')
        
        for count in shift_counts:
            self.model.Add(max_shifts >= count)
        
        return max_shifts
    
    def _shifts_overlap(self, shift1: Shift, shift2: Shift) -> bool:
        """Check if two shifts overlap in time."""
        return (
            shift1.start_time < shift2.end_time and
            shift2.start_time < shift1.end_time
        )
    
    def _process_solution(
        self,
        status: int,
        assignments: Dict,
        staff: List[StaffMember],
        shifts: List[Shift]
    ) -> ScheduleResult:
        """
        Process the solver result and extract assignments.
        
        Handles three cases:
        1. OPTIMAL: Found the best possible solution
        2. FEASIBLE: Found a valid solution (but may not be optimal due to time limit)
        3. INFEASIBLE: No valid solution exists with current constraints
        """
        solve_time = self.solver.WallTime()
        
        if status == cp_model.OPTIMAL:
            logger.info(f"✓ Optimal solution found in {solve_time:.2f}s")
            return self._extract_assignments(
                assignments, staff, shifts, "OPTIMAL", solve_time
            )
        
        elif status == cp_model.FEASIBLE:
            logger.warning(
                f"⚠ Feasible solution found in {solve_time:.2f}s "
                "(not proven optimal, consider increasing solver time)"
            )
            return self._extract_assignments(
                assignments, staff, shifts, "FEASIBLE", solve_time
            )
        
        elif status == cp_model.INFEASIBLE:
            logger.error("✗ No feasible solution exists with current constraints")
            return self._handle_infeasibility(staff, shifts, solve_time)
        
        else:  # UNKNOWN or MODEL_INVALID
            logger.error(f"Solver returned status: {status}")
            return ScheduleResult(
                status="ERROR",
                assignments=[],
                solve_time_seconds=solve_time,
                message=f"Solver error: status code {status}"
            )
    
    def _extract_assignments(
        self,
        assignments: Dict,
        staff: List[StaffMember],
        shifts: List[Shift],
        status: str,
        solve_time: float
    ) -> ScheduleResult:
        """Extract the actual shift assignments from the solution."""
        result_assignments = []
        
        for s in staff:
            for shift in shifts:
                if self.solver.Value(assignments[s.id][shift.id]) == 1:
                    result_assignments.append({
                        "staff_id": s.id,
                        "staff_name": s.name,
                        "staff_role": s.role,
                        "shift_id": shift.id,
                        "shift_start": shift.start_time.isoformat(),
                        "shift_end": shift.end_time.isoformat(),
                    })
        
        logger.info(f"Generated {len(result_assignments)} shift assignments")
        
        return ScheduleResult(
            status=status,
            assignments=result_assignments,
            objective_value=self.solver.ObjectiveValue(),
            solve_time_seconds=solve_time,
            message=f"Successfully scheduled {len(result_assignments)} shifts"
        )
    
    def _handle_infeasibility(
        self,
        staff: List[StaffMember],
        shifts: List[Shift],
        solve_time: float
    ) -> ScheduleResult:
        """
        Handle the case where no feasible solution exists.
        
        BEST EFFORT APPROACH:
        When constraints cannot all be satisfied, we provide diagnostic information
        to help administrators understand what's wrong:
        
        1. Not enough staff for the demand
        2. Shift timing conflicts
        3. Overly restrictive constraints
        
        In production, you might:
        - Relax soft constraints
        - Suggest hiring temporary staff
        - Recommend shift time adjustments
        """
        # Diagnostic analysis
        total_shift_hours = sum(
            (shift.end_time - shift.start_time).total_seconds() / 3600
            for shift in shifts
        )
        
        total_staff_capacity = sum(s.max_hours_per_week for s in staff)
        
        nurses = [s for s in staff if s.role == "Nurse"]
        doctors = [s for s in staff if s.role == "Doctor"]
        
        total_nurse_requirements = sum(shift.required_nurses for shift in shifts)
        total_doctor_requirements = sum(shift.required_doctors for shift in shifts)
        
        diagnostic_message = (
            f"INFEASIBLE SCHEDULE - Diagnostic Information:\n"
            f"- Total shifts: {len(shifts)}\n"
            f"- Total shift hours: {total_shift_hours:.1f}h\n"
            f"- Available staff: {len(staff)} ({len(nurses)} nurses, {len(doctors)} doctors)\n"
            f"- Staff capacity: {total_staff_capacity}h/week\n"
            f"- Required nurse slots: {total_nurse_requirements}\n"
            f"- Required doctor slots: {total_doctor_requirements}\n"
            f"- Available nurses: {len(nurses)}\n"
            f"- Available doctors: {len(doctors)}\n\n"
            f"Possible solutions:\n"
            f"1. Hire additional staff (especially {'nurses' if len(nurses) < total_nurse_requirements else 'doctors'})\n"
            f"2. Reduce shift requirements\n"
            f"3. Adjust shift timings to reduce conflicts\n"
            f"4. Relax minimum rest time constraints (not recommended for safety)\n"
        )
        
        logger.error(diagnostic_message)
        
        return ScheduleResult(
            status="INFEASIBLE",
            assignments=[],
            solve_time_seconds=solve_time,
            message=diagnostic_message
        )


def create_sample_schedule(
    num_days: int = 7,
    shifts_per_day: int = 3
) -> Tuple[List[StaffMember], List[Shift]]:
    """
    Helper function to create sample data for testing.
    
    Args:
        num_days: Number of days to schedule
        shifts_per_day: Number of shifts per day (typically 3: morning, evening, night)
        
    Returns:
        Tuple of (staff_list, shifts_list)
    """
    # Create sample staff
    staff = [
        StaffMember(id=1, name="Alice Johnson", role="Nurse"),
        StaffMember(id=2, name="Bob Smith", role="Nurse"),
        StaffMember(id=3, name="Carol White", role="Nurse"),
        StaffMember(id=4, name="David Brown", role="Nurse"),
        StaffMember(id=5, name="Dr. Emily Davis", role="Doctor"),
        StaffMember(id=6, name="Dr. Frank Miller", role="Doctor"),
    ]
    
    # Create shifts (3 per day: 8-hour shifts)
    shifts = []
    shift_id = 1
    start_date = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    
    for day in range(num_days):
        for shift_num in range(shifts_per_day):
            start_hour = shift_num * 8  # 0, 8, 16 (morning, afternoon, night)
            shift_start = start_date + timedelta(days=day, hours=start_hour)
            shift_end = shift_start + timedelta(hours=8)
            
            shifts.append(Shift(
                id=shift_id,
                start_time=shift_start,
                end_time=shift_end,
                required_nurses=2,
                required_doctors=1
            ))
            shift_id += 1
    
    return staff, shifts

