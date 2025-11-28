"""
Test suite for Staff Scheduling Agent.

This file demonstrates the scheduler's capabilities and can be used
for validation and testing.
"""

import sys
from datetime import datetime, timedelta
from scheduler import (
    StaffScheduler,
    StaffMember,
    Shift,
    create_sample_schedule
)


def test_basic_scheduling():
    """Test basic scheduling with sufficient staff."""
    print("\n" + "="*70)
    print("TEST 1: Basic Scheduling (Sufficient Staff)")
    print("="*70)
    
    # Create staff
    staff = [
        StaffMember(id=1, name="Alice Johnson", role="Nurse"),
        StaffMember(id=2, name="Bob Smith", role="Nurse"),
        StaffMember(id=3, name="Carol White", role="Nurse"),
        StaffMember(id=4, name="Dr. Emily Davis", role="Doctor"),
        StaffMember(id=5, name="Dr. Frank Miller", role="Doctor"),
    ]
    
    # Create shifts for 3 days (3 shifts per day)
    shifts = []
    start_date = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    shift_id = 1
    
    for day in range(3):
        for shift_num in range(3):  # Morning, Afternoon, Night
            start_hour = shift_num * 8
            shift_start = start_date + timedelta(days=day, hours=start_hour)
            shift_end = shift_start + timedelta(hours=8)
            
            shifts.append(Shift(
                id=shift_id,
                start_time=shift_start,
                end_time=shift_end,
                required_nurses=1,
                required_doctors=1
            ))
            shift_id += 1
    
    # Patient forecast
    patient_forecast = {}
    for shift in shifts:
        key = shift.start_time.strftime("%Y-%m-%d-%H")
        patient_forecast[key] = 10  # 10 patients per shift
    
    # Run scheduler
    scheduler = StaffScheduler(min_rest_hours=12, max_solver_time_seconds=30)
    result = scheduler.optimize_schedule(staff, shifts, patient_forecast)
    
    # Print results
    print(f"\nStatus: {result.status}")
    print(f"Solve Time: {result.solve_time_seconds:.3f} seconds")
    print(f"Total Assignments: {len(result.assignments)}")
    print(f"Objective Value: {result.objective_value}")
    
    if result.assignments:
        print("\nAssignments:")
        for assignment in result.assignments[:10]:  # Show first 10
            print(f"  - {assignment['staff_name']} ({assignment['staff_role']}) "
                  f"→ Shift {assignment['shift_id']} "
                  f"({assignment['shift_start']} to {assignment['shift_end']})")
        if len(result.assignments) > 10:
            print(f"  ... and {len(result.assignments) - 10} more")
    
    return result.status == "OPTIMAL" or result.status == "FEASIBLE"


def test_insufficient_staff():
    """Test scheduling with insufficient staff (should be infeasible)."""
    print("\n" + "="*70)
    print("TEST 2: Insufficient Staff (Expected: INFEASIBLE)")
    print("="*70)
    
    # Only 2 staff members
    staff = [
        StaffMember(id=1, name="Alice Johnson", role="Nurse"),
        StaffMember(id=2, name="Dr. Bob Smith", role="Doctor"),
    ]
    
    # Create many shifts requiring more staff
    shifts = []
    start_date = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    shift_id = 1
    
    for day in range(7):  # 7 days
        for shift_num in range(3):  # 3 shifts per day
            start_hour = shift_num * 8
            shift_start = start_date + timedelta(days=day, hours=start_hour)
            shift_end = shift_start + timedelta(hours=8)
            
            shifts.append(Shift(
                id=shift_id,
                start_time=shift_start,
                end_time=shift_end,
                required_nurses=2,  # Need 2 nurses but only have 1
                required_doctors=1
            ))
            shift_id += 1
    
    patient_forecast = {}
    
    # Run scheduler
    scheduler = StaffScheduler(min_rest_hours=12, max_solver_time_seconds=30)
    result = scheduler.optimize_schedule(staff, shifts, patient_forecast)
    
    # Print results
    print(f"\nStatus: {result.status}")
    print(f"Solve Time: {result.solve_time_seconds:.3f} seconds")
    
    if result.status == "INFEASIBLE":
        print("\n✓ Correctly identified infeasibility")
        print("\nDiagnostic Message:")
        print(result.message)
    
    return result.status == "INFEASIBLE"


def test_rest_time_constraints():
    """Test that minimum rest time constraints are enforced."""
    print("\n" + "="*70)
    print("TEST 3: Rest Time Constraints")
    print("="*70)
    
    staff = [
        StaffMember(id=1, name="Alice Johnson", role="Nurse"),
        StaffMember(id=2, name="Dr. Bob Smith", role="Doctor"),
    ]
    
    # Create back-to-back shifts with insufficient rest time
    start_date = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    
    shifts = [
        Shift(
            id=1,
            start_time=start_date,
            end_time=start_date + timedelta(hours=8),
            required_nurses=1,
            required_doctors=1
        ),
        Shift(
            id=2,
            start_time=start_date + timedelta(hours=10),  # Only 2 hours rest!
            end_time=start_date + timedelta(hours=18),
            required_nurses=1,
            required_doctors=1
        ),
    ]
    
    patient_forecast = {}
    
    # Run scheduler with 12-hour minimum rest
    scheduler = StaffScheduler(min_rest_hours=12, max_solver_time_seconds=30)
    result = scheduler.optimize_schedule(staff, shifts, patient_forecast)
    
    print(f"\nStatus: {result.status}")
    print(f"Total Assignments: {len(result.assignments)}")
    
    # Check that no staff member is assigned to both shifts
    if result.assignments:
        staff_shifts = {}
        for assignment in result.assignments:
            staff_id = assignment['staff_id']
            if staff_id not in staff_shifts:
                staff_shifts[staff_id] = []
            staff_shifts[staff_id].append(assignment['shift_id'])
        
        print("\nStaff Assignments:")
        for staff_id, shift_ids in staff_shifts.items():
            print(f"  Staff {staff_id}: Shifts {shift_ids}")
            if len(shift_ids) == 2 and 1 in shift_ids and 2 in shift_ids:
                print("  ✗ ERROR: Staff assigned to both shifts (violates rest time)")
                return False
        
        print("\n✓ Rest time constraints properly enforced")
        return True
    
    return True


def test_nurse_patient_ratio():
    """Test that nurse-to-patient ratio is maintained."""
    print("\n" + "="*70)
    print("TEST 4: Nurse-to-Patient Ratio")
    print("="*70)
    
    staff = [
        StaffMember(id=1, name="Alice", role="Nurse"),
        StaffMember(id=2, name="Bob", role="Nurse"),
        StaffMember(id=3, name="Carol", role="Nurse"),
        StaffMember(id=4, name="Dr. David", role="Doctor"),
    ]
    
    start_date = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    
    shifts = [
        Shift(
            id=1,
            start_time=start_date,
            end_time=start_date + timedelta(hours=8),
            required_nurses=1,  # Will be increased by forecast
            required_doctors=1
        ),
    ]
    
    # High patient forecast: 20 patients → need 5 nurses (1:4 ratio)
    patient_forecast = {
        start_date.strftime("%Y-%m-%d-%H"): 20
    }
    
    scheduler = StaffScheduler(min_rest_hours=12, max_solver_time_seconds=30)
    result = scheduler.optimize_schedule(staff, shifts, patient_forecast)
    
    print(f"\nStatus: {result.status}")
    print(f"Patient Forecast: 20 patients")
    print(f"Required Nurses (1:4 ratio): 5")
    print(f"Available Nurses: 3")
    
    if result.status == "INFEASIBLE":
        print("\n✓ Correctly identified insufficient nurses for patient load")
        return True
    
    return False


def test_large_scale_scheduling():
    """Test with larger dataset to measure performance."""
    print("\n" + "="*70)
    print("TEST 5: Large-Scale Scheduling (Performance Test)")
    print("="*70)
    
    # Create larger staff pool
    staff = []
    for i in range(20):
        if i < 15:
            staff.append(StaffMember(id=i+1, name=f"Nurse {i+1}", role="Nurse"))
        else:
            staff.append(StaffMember(id=i+1, name=f"Dr. {i+1}", role="Doctor"))
    
    # Create 7 days of shifts (3 per day = 21 shifts)
    staff_list, shifts = create_sample_schedule(num_days=7, shifts_per_day=3)
    
    # Use the larger staff pool
    patient_forecast = {}
    for shift in shifts:
        key = shift.start_time.strftime("%Y-%m-%d-%H")
        patient_forecast[key] = 15
    
    print(f"\nProblem Size:")
    print(f"  - Staff: {len(staff)}")
    print(f"  - Shifts: {len(shifts)}")
    print(f"  - Decision Variables: {len(staff) * len(shifts)}")
    
    scheduler = StaffScheduler(min_rest_hours=12, max_solver_time_seconds=30)
    result = scheduler.optimize_schedule(staff, shifts, patient_forecast)
    
    print(f"\nStatus: {result.status}")
    print(f"Solve Time: {result.solve_time_seconds:.3f} seconds")
    print(f"Total Assignments: {len(result.assignments)}")
    print(f"Objective Value: {result.objective_value}")
    
    # Calculate workload distribution
    if result.assignments:
        workload = {}
        for assignment in result.assignments:
            staff_id = assignment['staff_id']
            workload[staff_id] = workload.get(staff_id, 0) + 1
        
        print(f"\nWorkload Distribution:")
        print(f"  Min shifts: {min(workload.values())}")
        print(f"  Max shifts: {max(workload.values())}")
        print(f"  Avg shifts: {sum(workload.values()) / len(workload):.1f}")
        print(f"  Variance: {max(workload.values()) - min(workload.values())}")
    
    return result.status in ["OPTIMAL", "FEASIBLE"]


def run_all_tests():
    """Run all test cases."""
    print("\n" + "="*70)
    print("STAFF SCHEDULING AGENT - TEST SUITE")
    print("="*70)
    
    tests = [
        ("Basic Scheduling", test_basic_scheduling),
        ("Insufficient Staff", test_insufficient_staff),
        ("Rest Time Constraints", test_rest_time_constraints),
        ("Nurse-Patient Ratio", test_nurse_patient_ratio),
        ("Large-Scale Performance", test_large_scale_scheduling),
    ]
    
    results = []
    for test_name, test_func in tests:
        try:
            passed = test_func()
            results.append((test_name, passed))
        except Exception as e:
            print(f"\n✗ Test failed with exception: {e}")
            results.append((test_name, False))
    
    # Summary
    print("\n" + "="*70)
    print("TEST SUMMARY")
    print("="*70)
    
    for test_name, passed in results:
        status = "✓ PASS" if passed else "✗ FAIL"
        print(f"{status}: {test_name}")
    
    total_passed = sum(1 for _, passed in results if passed)
    print(f"\nTotal: {total_passed}/{len(results)} tests passed")
    
    return total_passed == len(results)


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)

