# Staff Scheduling Agent - Architecture Decisions

## 🏗️ Principal Architect's Design Rationale

This document explains the key architectural decisions made in the Staff Scheduling Agent and the reasoning behind them.

---

## 1. Why Constraint Programming over Heuristic Algorithms?

### Decision: Use Google OR-Tools CP-SAT Solver

### Alternatives Considered:
1. **Greedy Algorithm** - Assign shifts to first available staff
2. **Genetic Algorithm** - Evolve solutions over generations
3. **Simulated Annealing** - Probabilistic optimization
4. **Rule-Based Heuristic** - Simple if-then rules

### Why We Chose CP-SAT:

#### ✅ Mathematical Guarantees
- **Greedy algorithms** can get stuck in local optima
- **CP-SAT** provides provably optimal solutions when found
- Can prove when NO solution exists (infeasibility detection)

**Example**: A greedy algorithm might assign all easy shifts first, leaving impossible combinations for later. CP-SAT considers the entire problem space.

#### ✅ Fairness and Equity
- Healthcare staff burnout is a critical issue
- CP-SAT can enforce balanced workload distribution
- Prevents scenarios where some staff work 60 hours while others work 20

**Objective Function**: We minimize the maximum shift count across all staff, ensuring fairness.

#### ✅ Complex Constraint Handling
Healthcare scheduling has interdependent constraints:
- Legal requirements (rest time)
- Safety requirements (nurse-to-patient ratios)
- Operational requirements (shift coverage)
- Personal preferences (soft constraints)

CP-SAT handles these elegantly in a unified framework.

#### ✅ Flexibility and Maintainability
Adding new constraints is trivial:
```python
# New constraint: No more than 5 consecutive days
self.model.Add(sum(assignments_in_5_days) <= 5)
```

With heuristics, you'd need to rewrite the entire algorithm.

#### ✅ Diagnostic Capabilities
When infeasible, CP-SAT helps identify conflicting constraints:
- "Not enough nurses for patient load"
- "Rest time requirements impossible with current shifts"

This is invaluable for hospital administrators.

### Performance Trade-off
- **CP-SAT**: Slower (seconds) but optimal
- **Greedy**: Faster (milliseconds) but suboptimal

**Our Choice**: Healthcare is safety-critical. We prioritize optimality over speed. A few seconds of computation is acceptable for weekly/monthly schedules.

---

## 2. Hard vs. Soft Constraints

### Design Philosophy: Safety First, Optimization Second

### Hard Constraints (MUST be satisfied)

#### 1. No Overlapping Shifts
```python
# A person cannot be in two places at once
self.model.Add(shift1_assignment + shift2_assignment <= 1)
```
**Rationale**: Physical impossibility. Non-negotiable.

#### 2. Minimum Rest Time (12 hours)
```python
if time_gap < MIN_REST_HOURS:
    self.model.Add(shift1_assignment + shift2_assignment <= 1)
```
**Rationale**: 
- Legal requirement in many jurisdictions
- Patient safety - fatigued staff make errors
- Staff health and wellbeing

**Research**: Studies show medical errors increase by 36% after 24 hours without rest.

#### 3. Nurse-to-Patient Ratio
```python
required_nurses = (forecasted_patients + 3) // 4  # 1:4 ratio
self.model.Add(sum(nurses_assigned) >= required_nurses)
```
**Rationale**:
- **Critical safety constraint**
- Insufficient ratios linked to increased mortality
- Regulatory requirement in many regions

**Evidence**: JAMA study (2002) found each additional patient per nurse increased mortality by 7%.

#### 4. Shift Coverage
```python
self.model.Add(sum(staff_assigned_to_shift) >= required_staff)
```
**Rationale**: Cannot operate without minimum staff. Patient care would be compromised.

### Soft Constraints (Nice to have)

#### 1. Balanced Workload
```python
# Minimize the maximum shift count
self.model.Minimize(max_shifts_per_person)
```
**Rationale**: 
- Improves job satisfaction
- Reduces burnout
- Increases retention

**Trade-off**: Can be relaxed if necessary to find feasible solution.

#### 2. Staff Preferences
```python
# Bonus for preferred shifts (not implemented yet)
if shift in staff.preferred_shifts:
    preference_bonus += 1
```
**Rationale**: Happy staff = better patient care. But safety comes first.

---

## 3. Technology Stack Choices

### Python 3.10
**Why**: 
- Type hints for better code quality
- Excellent OR-Tools support
- Rich ecosystem for data processing

### FastAPI
**Why**:
- **Performance**: Async support, faster than Flask
- **Validation**: Pydantic models catch errors early
- **Documentation**: Auto-generated OpenAPI docs
- **Modern**: Type hints, async/await

**Alternative Considered**: Flask
**Rejected Because**: No built-in async, manual validation, slower

### Google OR-Tools
**Why**:
- **Industry Standard**: Used by Google, Uber, etc.
- **Performance**: Written in C++, Python bindings
- **Features**: Multiple solvers (CP-SAT, MIP, routing)
- **Free**: Apache 2.0 license

**Alternative Considered**: Gurobi, CPLEX
**Rejected Because**: Commercial licenses, expensive for hospitals

### PostgreSQL
**Why**:
- **Reliability**: ACID compliance
- **Performance**: Handles complex queries
- **JSON Support**: Flexible schema for schedules
- **Open Source**: No licensing costs

---

## 4. API Design Decisions

### RESTful Endpoints

#### POST /schedule
**Design**: Stateless, accepts full problem definition
**Why**: 
- Idempotent - same input = same output
- Testable - no hidden state
- Scalable - can run multiple instances

**Alternative**: WebSocket for streaming updates
**Rejected**: Optimization is batch process, not real-time stream

#### GET /health
**Design**: Simple status check
**Why**: 
- Kubernetes/Docker health checks
- Load balancer monitoring
- Zero-downtime deployments

### Request/Response Format

#### Decision: JSON with ISO 8601 dates
```json
{
  "start_time": "2024-01-01T08:00:00",
  "end_time": "2024-01-01T16:00:00"
}
```

**Why**:
- **Standard**: ISO 8601 is universal
- **Timezone-aware**: Can add +00:00 for UTC
- **Parseable**: Works in all languages

**Alternative**: Unix timestamps
**Rejected**: Less human-readable, timezone confusion

### Error Handling

#### Decision: Return 200 OK even for INFEASIBLE
```json
{
  "status": "INFEASIBLE",
  "message": "Not enough staff..."
}
```

**Why**:
- **Not an error**: The solver worked correctly
- **Diagnostic info**: Client needs the details
- **Actionable**: Message tells admin what to fix

**Alternative**: Return 400 Bad Request
**Rejected**: Not a client error, problem is valid

---

## 5. Scalability Considerations

### Current Design: Single-Instance Optimization

**Suitable For**:
- Small-medium hospitals (< 200 staff)
- Weekly/monthly scheduling
- 30-second solve times acceptable

### Future Scalability Options:

#### 1. Horizontal Scaling
```yaml
# Multiple instances behind load balancer
replicas: 3
```
**When**: High request volume (multiple departments scheduling simultaneously)

#### 2. Distributed Solving
```python
# Split problem into sub-problems
morning_shifts = optimize(morning_staff, morning_shifts)
evening_shifts = optimize(evening_staff, evening_shifts)
```
**When**: Very large hospitals (500+ staff)

#### 3. Incremental Scheduling
```python
# Schedule week-by-week instead of month-at-once
for week in month:
    schedule_week(week)
```
**When**: Solve times exceed 60 seconds

### Current Bottlenecks:
1. **Solver Time**: O(exponential) in worst case
2. **Memory**: All variables held in memory
3. **Single-threaded**: CP-SAT uses multiple threads internally, but API is single-process

### Mitigation Strategies:
1. **Time Limits**: 30-second default timeout
2. **Problem Decomposition**: Schedule by department
3. **Caching**: Cache similar problem solutions

---

## 6. Security Considerations

### Current Implementation:

#### 1. Input Validation
```python
@validator('role')
def validate_role(cls, v):
    if v not in ['Nurse', 'Doctor']:
        raise ValueError('Invalid role')
```
**Protection**: SQL injection, XSS, invalid data

#### 2. Non-Root Container
```dockerfile
USER scheduler  # Run as non-root user
```
**Protection**: Container escape attacks

#### 3. Health Check Isolation
```python
@app.get("/health")  # No authentication needed
```
**Rationale**: Monitoring tools need access, no sensitive data

### Future Security Enhancements:

#### 1. Authentication
```python
@app.post("/schedule")
async def schedule(token: str = Depends(verify_token)):
    # Only authenticated users can schedule
```

#### 2. Rate Limiting
```python
@limiter.limit("10/minute")
async def schedule():
    # Prevent DoS attacks
```

#### 3. Audit Logging
```python
logger.info(f"User {user_id} scheduled {len(shifts)} shifts")
# Track who made what changes
```

---

## 7. Testing Strategy

### Unit Tests
- Test individual constraint functions
- Test edge cases (empty staff, no shifts)
- Test validation logic

### Integration Tests
- Test full optimization pipeline
- Test API endpoints
- Test database interactions

### Performance Tests
- Measure solve times for various problem sizes
- Identify performance bottlenecks
- Ensure sub-30-second solves for typical problems

### Scenario Tests (Implemented in test_scheduler.py)
1. **Basic Scheduling**: Sufficient staff, should be OPTIMAL
2. **Insufficient Staff**: Should be INFEASIBLE with diagnostic
3. **Rest Time**: Should enforce 12-hour minimum
4. **Patient Ratios**: Should scale nurses with patient load
5. **Large Scale**: 20 staff, 21 shifts, performance test

---

## 8. Operational Considerations

### Monitoring

#### Key Metrics:
1. **Solve Time**: Should be < 30 seconds
2. **Success Rate**: % of OPTIMAL vs FEASIBLE vs INFEASIBLE
3. **Request Rate**: Requests per minute
4. **Error Rate**: 5xx errors

#### Alerting:
- Alert if solve time > 60 seconds (problem too complex)
- Alert if error rate > 5% (system issue)
- Alert if all schedules INFEASIBLE (data issue)

### Logging

```python
logger.info(f"Optimization complete: {result.status}")
logger.debug(f"Constraint violations: {violations}")
logger.error(f"Solver failed: {error}")
```

**Levels**:
- **INFO**: Normal operations
- **DEBUG**: Detailed solver progress
- **ERROR**: Failures and exceptions

### Deployment

#### Docker Benefits:
- **Reproducibility**: Same environment everywhere
- **Isolation**: Dependencies don't conflict
- **Scalability**: Easy to replicate

#### Health Checks:
```yaml
healthcheck:
  test: ["CMD", "curl", "http://localhost:8002/health"]
  interval: 30s
```

---

## 9. Future Enhancements

### Short Term (Next Sprint)
1. **Skill Matching**: Match staff skills to shift requirements
2. **Shift Preferences**: Soft constraint for preferred shifts
3. **Seniority Rules**: Senior staff get priority on preferred shifts

### Medium Term (Next Quarter)
1. **Multi-Objective Optimization**: Balance cost, fairness, preferences
2. **Shift Swapping**: Allow staff to trade shifts
3. **Vacation Handling**: Block out unavailable dates

### Long Term (Next Year)
1. **Machine Learning**: Predict which schedules will be accepted
2. **Real-Time Adjustments**: Handle last-minute call-outs
3. **Mobile App**: Staff can view/request shifts

---

## 10. Lessons Learned

### What Worked Well:
1. **CP-SAT Solver**: Excellent performance and flexibility
2. **FastAPI**: Great developer experience
3. **Type Hints**: Caught many bugs early
4. **Comprehensive Testing**: Found edge cases before production

### What Could Be Improved:
1. **Documentation**: More inline comments needed
2. **Error Messages**: Could be more actionable
3. **Performance**: Large problems still slow

### Best Practices:
1. **Start Simple**: Basic constraints first, add complexity later
2. **Test Early**: Write tests before implementation
3. **Monitor Everything**: Metrics reveal issues before users complain
4. **Document Decisions**: This document! Future developers will thank you.

---

## Conclusion

The Staff Scheduling Agent uses **Constraint Programming** because healthcare scheduling is a **safety-critical optimization problem** that requires **mathematical guarantees**, not heuristic approximations.

Every design decision prioritizes:
1. **Patient Safety** (hard constraints)
2. **Staff Wellbeing** (rest time, fairness)
3. **Operational Efficiency** (optimization objective)

The result is a robust, scalable, and maintainable system that hospitals can trust with their most valuable resource: their people.

---

**Author**: Principal Software Architect  
**Date**: November 2024  
**Version**: 1.0

