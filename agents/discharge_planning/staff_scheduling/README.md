# Staff Scheduling Agent

## Overview

The **Staff Scheduling Agent** is a microservice that optimizes hospital staff rosters (nurses and doctors) based on patient demand forecasts and operational constraints. It uses **Google OR-Tools CP-SAT solver** to formulate scheduling as a Constraint Satisfaction Problem (CSP).

## Why Constraint Programming?

### Advantages Over Heuristic/Greedy Algorithms

1. **Mathematical Guarantees**: CSP solvers provide provably optimal or feasible solutions when they exist. Greedy algorithms can get stuck in local optima.

2. **Fairness**: The solver can balance workload across all staff members uniformly, preventing burnout and ensuring equitable shift distribution.

3. **Complex Constraints**: Healthcare scheduling has multiple interdependent constraints (rest periods, ratios, preferences, legal requirements). CSP solvers handle these elegantly.

4. **Flexibility**: Easy to add new constraints (e.g., skill matching, seniority rules) without rewriting the entire algorithm.

5. **Infeasibility Detection**: The solver can prove when no valid solution exists and help identify which constraints are causing conflicts.

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│                  Staff Scheduling Agent                  │
│                                                           │
│  ┌─────────────┐    ┌──────────────┐    ┌────────────┐ │
│  │   FastAPI   │───▶│   Scheduler  │───▶│  OR-Tools  │ │
│  │   (api.py)  │    │(scheduler.py)│    │  CP-SAT    │ │
│  └─────────────┘    └──────────────┘    └────────────┘ │
│         │                    │                           │
│         │                    │                           │
│         ▼                    ▼                           │
│  ┌─────────────┐    ┌──────────────┐                   │
│  │   Config    │    │  PostgreSQL  │                   │
│  │ (config.py) │    │   Database   │                   │
│  └─────────────┘    └──────────────┘                   │
└─────────────────────────────────────────────────────────┘
```

## Constraints

### Hard Constraints (MUST be satisfied)

1. **No Overlapping Shifts**: A staff member cannot work two shifts at the same time
2. **Minimum Rest Time**: 12 hours minimum rest between consecutive shifts (configurable)
3. **Staffing Requirements**: Each shift must have the required number of nurses and doctors
4. **Nurse-to-Patient Ratio**: Maintain safe ratios based on patient forecast (default 1:4)

### Soft Constraints (Nice to have)

1. **Balanced Workload**: Distribute shifts fairly across all staff members
2. **Staff Preferences**: Consider preferred shifts when possible
3. **Weekend Rotation**: Fair distribution of weekend shifts

## API Endpoints

### POST `/schedule`

Optimize staff schedule based on demand forecast.

**Request Body:**
```json
{
  "staff": [
    {
      "id": 1,
      "name": "Alice Johnson",
      "role": "Nurse",
      "max_hours_per_week": 40
    },
    {
      "id": 2,
      "name": "Dr. Bob Smith",
      "role": "Doctor",
      "max_hours_per_week": 40
    }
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
  },
  "min_rest_hours": 12,
  "max_solver_time_seconds": 30
}
```

**Response:**
```json
{
  "status": "OPTIMAL",
  "assignments": [
    {
      "staff_id": 1,
      "staff_name": "Alice Johnson",
      "staff_role": "Nurse",
      "shift_id": 1,
      "shift_start": "2024-01-01T08:00:00",
      "shift_end": "2024-01-01T16:00:00"
    }
  ],
  "objective_value": 3.0,
  "solve_time_seconds": 0.15,
  "message": "Successfully scheduled 6 shifts",
  "total_assignments": 6
}
```

**Status Values:**
- `OPTIMAL`: Best possible solution found and proven
- `FEASIBLE`: Valid solution found (may not be optimal due to time limit)
- `INFEASIBLE`: No valid solution exists with current constraints

### GET `/health`

Health check endpoint.

**Response:**
```json
{
  "status": "healthy",
  "service": "staff-scheduling-agent",
  "version": "1.0.0",
  "timestamp": "2024-01-01T12:00:00"
}
```

### GET `/constraints`

Get information about scheduling constraints.

## Installation

### Using Docker (Recommended)

```bash
# Build the image
docker build -t staff-scheduling-agent .

# Run the container
docker run -p 8002:8002 \
  -e DATABASE_URL="postgresql://user:pass@host:5432/db" \
  -e MIN_REST_HOURS=12 \
  -e MAX_SOLVER_TIME_SECONDS=30 \
  staff-scheduling-agent
```

### Using Python Virtual Environment

```bash
# Create virtual environment
python3.10 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Run the application
python api.py
```

## Configuration

Environment variables (see `config.py`):

| Variable | Description | Default |
|----------|-------------|---------|
| `DATABASE_URL` | PostgreSQL connection string | `postgresql://postgres:postgres@localhost:5432/hospital_db` |
| `MIN_REST_HOURS` | Minimum rest between shifts | `12` |
| `SHIFT_DURATION_HOURS` | Standard shift duration | `8` |
| `NURSE_TO_PATIENT_RATIO` | Default nurse-to-patient ratio | `1:4` |
| `MAX_SOLVER_TIME_SECONDS` | Maximum solver runtime | `30` |
| `LOG_LEVEL` | Logging level | `INFO` |

## Testing

### Example Request (using curl)

```bash
curl -X POST http://localhost:8002/schedule \
  -H "Content-Type: application/json" \
  -d '{
    "staff": [
      {"id": 1, "name": "Alice", "role": "Nurse"},
      {"id": 2, "name": "Bob", "role": "Nurse"},
      {"id": 3, "name": "Dr. Carol", "role": "Doctor"}
    ],
    "shifts": [
      {
        "id": 1,
        "start_time": "2024-01-01T08:00:00",
        "end_time": "2024-01-01T16:00:00",
        "required_nurses": 1,
        "required_doctors": 1
      }
    ],
    "patient_forecast": {
      "2024-01-01-08": 15
    }
  }'
```

### Example Request (using Python)

```python
import requests

response = requests.post(
    "http://localhost:8002/schedule",
    json={
        "staff": [
            {"id": 1, "name": "Alice", "role": "Nurse"},
            {"id": 2, "name": "Bob", "role": "Nurse"},
        ],
        "shifts": [
            {
                "id": 1,
                "start_time": "2024-01-01T08:00:00",
                "end_time": "2024-01-01T16:00:00",
                "required_nurses": 1,
                "required_doctors": 0
            }
        ],
        "patient_forecast": {"2024-01-01-08": 10}
    }
)

print(response.json())
```

## Handling Infeasibility

When the solver returns `INFEASIBLE`, it means no valid schedule exists with the current constraints. The response will include diagnostic information:

```json
{
  "status": "INFEASIBLE",
  "assignments": [],
  "message": "INFEASIBLE SCHEDULE - Diagnostic Information:\n- Total shifts: 21\n- Available staff: 4 (3 nurses, 1 doctors)\n- Required nurse slots: 42\n...\nPossible solutions:\n1. Hire additional staff\n2. Reduce shift requirements\n3. Adjust shift timings"
}
```

### Common Causes of Infeasibility

1. **Insufficient Staff**: Not enough nurses/doctors for the demand
2. **Tight Constraints**: Rest time requirements make scheduling impossible
3. **Shift Conflicts**: Too many overlapping shift requirements
4. **Unrealistic Ratios**: Nurse-to-patient ratio cannot be met

### Solutions

1. **Hire temporary staff** during high-demand periods
2. **Adjust shift timings** to reduce conflicts
3. **Relax soft constraints** (not recommended for hard constraints like rest time)
4. **Increase solver time** to find more complex solutions

## Performance

- **Small instances** (10 staff, 20 shifts): < 1 second
- **Medium instances** (50 staff, 100 shifts): 5-15 seconds
- **Large instances** (100+ staff, 200+ shifts): 30-60 seconds

The solver time limit can be adjusted via `max_solver_time_seconds` parameter.

## Integration with Other Agents

This agent integrates with:

1. **Patient Demand Forecasting Agent** (Port 8001): Receives patient forecasts
2. **Resource Allocation Agent** (Port 8003): Coordinates with bed/equipment allocation

## Tech Stack

- **Python 3.10**: Modern Python with type hints
- **FastAPI**: High-performance async web framework
- **Google OR-Tools**: Industrial-grade optimization solver
- **Pydantic**: Data validation and serialization
- **PostgreSQL**: Persistent storage for schedules
- **Docker**: Containerization for deployment

## License

Internal use only - Hospital AI System

## Support

For issues or questions, contact the development team.

