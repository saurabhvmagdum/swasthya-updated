# Staff Scheduling Agent - Quick Start Guide

## 🚀 Quick Start (Docker)

### 1. Build and Run with Docker Compose

```bash
# Start all services (agent + database)
docker-compose up -d

# Check logs
docker-compose logs -f staff-scheduling-agent

# Stop services
docker-compose down
```

The API will be available at `http://localhost:8002`

### 2. Verify Installation

```bash
# Health check
curl http://localhost:8002/health

# Expected response:
# {
#   "status": "healthy",
#   "service": "staff-scheduling-agent",
#   "version": "1.0.0",
#   "timestamp": "2024-01-01T12:00:00"
# }
```

## 📝 Example Usage

### Simple Scheduling Request

```bash
curl -X POST http://localhost:8002/schedule \
  -H "Content-Type: application/json" \
  -d '{
    "staff": [
      {"id": 1, "name": "Alice Johnson", "role": "Nurse"},
      {"id": 2, "name": "Bob Smith", "role": "Nurse"},
      {"id": 3, "name": "Dr. Carol White", "role": "Doctor"}
    ],
    "shifts": [
      {
        "id": 1,
        "start_time": "2024-01-01T08:00:00",
        "end_time": "2024-01-01T16:00:00",
        "required_nurses": 1,
        "required_doctors": 1
      },
      {
        "id": 2,
        "start_time": "2024-01-01T16:00:00",
        "end_time": "2024-01-02T00:00:00",
        "required_nurses": 1,
        "required_doctors": 1
      }
    ],
    "patient_forecast": {
      "2024-01-01-08": 12,
      "2024-01-01-16": 15
    }
  }'
```

### Expected Response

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
    },
    {
      "staff_id": 2,
      "staff_name": "Bob Smith",
      "staff_role": "Nurse",
      "shift_id": 2,
      "shift_start": "2024-01-01T16:00:00",
      "shift_end": "2024-01-02T00:00:00"
    },
    {
      "staff_id": 3,
      "staff_name": "Dr. Carol White",
      "staff_role": "Doctor",
      "shift_id": 1,
      "shift_start": "2024-01-01T08:00:00",
      "shift_end": "2024-01-01T16:00:00"
    }
  ],
  "objective_value": 2.0,
  "solve_time_seconds": 0.15,
  "message": "Successfully scheduled 3 shifts",
  "total_assignments": 3
}
```

## 🧪 Run Tests

```bash
# Enter the container
docker exec -it staff-scheduling-agent bash

# Run tests
python test_scheduler.py
```

## 🔧 Local Development (Without Docker)

### 1. Setup Python Environment

```bash
# Create virtual environment
python3.10 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### 2. Start PostgreSQL (if needed)

```bash
# Using Docker
docker run -d \
  --name postgres \
  -e POSTGRES_PASSWORD=postgres \
  -e POSTGRES_DB=hospital_db \
  -p 5432:5432 \
  postgres:15-alpine
```

### 3. Run the Application

```bash
python api.py
```

## 📊 Interactive API Documentation

Once running, visit:
- **Swagger UI**: http://localhost:8002/docs
- **ReDoc**: http://localhost:8002/redoc

## 🎯 Key Features

### Hard Constraints (Always Enforced)
- ✅ No overlapping shifts
- ✅ Minimum 12-hour rest between shifts
- ✅ Required staff per shift
- ✅ Nurse-to-patient ratios (1:4 default)

### Soft Constraints (Optimized)
- 📊 Balanced workload distribution
- 👥 Fair shift allocation

## 🔍 Understanding Results

### Status Values

| Status | Meaning |
|--------|---------|
| `OPTIMAL` | Best possible solution found and mathematically proven |
| `FEASIBLE` | Valid solution found (may not be optimal due to time limit) |
| `INFEASIBLE` | No valid solution exists with current constraints |

### What to do with INFEASIBLE results?

1. **Check diagnostic message** - it will tell you what's wrong
2. **Add more staff** - most common issue
3. **Adjust shift requirements** - reduce required staff per shift
4. **Relax constraints** - increase solver time or reduce rest hours (not recommended)

## 🎛️ Configuration

Environment variables:

```bash
# Minimum rest between shifts (hours)
MIN_REST_HOURS=12

# Maximum solver runtime (seconds)
MAX_SOLVER_TIME_SECONDS=30

# Nurse-to-patient ratio
NURSE_TO_PATIENT_RATIO=1:4

# Database connection
DATABASE_URL=postgresql://user:pass@host:5432/db
```

## 📈 Performance Tips

1. **Increase solver time** for complex schedules (100+ shifts)
2. **Break down large problems** - schedule week by week instead of month by month
3. **Pre-filter infeasible scenarios** - check if you have enough total staff hours

## 🐛 Troubleshooting

### Port already in use
```bash
# Check what's using port 8002
lsof -i :8002  # Linux/Mac
netstat -ano | findstr :8002  # Windows

# Change port in docker-compose.yml or config.py
```

### Solver takes too long
```bash
# Increase timeout
curl -X POST http://localhost:8002/schedule \
  -H "Content-Type: application/json" \
  -d '{
    ...
    "max_solver_time_seconds": 60
  }'
```

### Database connection errors
```bash
# Check if PostgreSQL is running
docker ps | grep postgres

# Check connection
psql postgresql://postgres:postgres@localhost:5432/hospital_db
```

## 📚 Next Steps

1. Read the full [README.md](README.md) for detailed documentation
2. Explore the [API documentation](http://localhost:8002/docs)
3. Check [scheduler.py](scheduler.py) for implementation details
4. Review [test_scheduler.py](test_scheduler.py) for more examples

## 🤝 Integration

This agent integrates with:
- **Patient Demand Forecasting Agent** (Port 8001) - receives forecasts
- **Resource Allocation Agent** (Port 8003) - coordinates resources

## 💡 Pro Tips

1. **Always provide patient forecasts** - they improve staffing accuracy
2. **Use realistic shift timings** - 8-hour shifts work best
3. **Monitor objective values** - lower is better (more balanced)
4. **Check solve times** - if consistently hitting timeout, simplify the problem

---

**Need Help?** Check the logs: `docker-compose logs -f staff-scheduling-agent`

