# Staff Scheduling Agent - Deployment Guide

## 📦 Deployment Options

### Option 1: Docker Compose (Recommended for Development)

```bash
# Clone repository
cd agents/staff_scheduling

# Start services
docker-compose up -d

# Verify
curl http://localhost:8002/health
```

**Includes**:
- Staff Scheduling Agent (Port 8002)
- PostgreSQL Database (Port 5432)
- Automatic restart on failure

---

### Option 2: Standalone Docker Container

```bash
# Build image
docker build -t staff-scheduling-agent:latest .

# Run container
docker run -d \
  --name staff-scheduling \
  -p 8002:8002 \
  -e DATABASE_URL="postgresql://user:pass@host:5432/db" \
  -e MIN_REST_HOURS=12 \
  -e MAX_SOLVER_TIME_SECONDS=30 \
  staff-scheduling-agent:latest

# Check logs
docker logs -f staff-scheduling
```

---

### Option 3: Kubernetes Deployment

#### deployment.yaml
```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: staff-scheduling-agent
  labels:
    app: staff-scheduling
spec:
  replicas: 2
  selector:
    matchLabels:
      app: staff-scheduling
  template:
    metadata:
      labels:
        app: staff-scheduling
    spec:
      containers:
      - name: staff-scheduling
        image: staff-scheduling-agent:latest
        ports:
        - containerPort: 8002
        env:
        - name: DATABASE_URL
          valueFrom:
            secretKeyRef:
              name: db-credentials
              key: url
        - name: MIN_REST_HOURS
          value: "12"
        - name: MAX_SOLVER_TIME_SECONDS
          value: "30"
        resources:
          requests:
            memory: "512Mi"
            cpu: "500m"
          limits:
            memory: "2Gi"
            cpu: "2000m"
        livenessProbe:
          httpGet:
            path: /health
            port: 8002
          initialDelaySeconds: 30
          periodSeconds: 10
        readinessProbe:
          httpGet:
            path: /health
            port: 8002
          initialDelaySeconds: 5
          periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: staff-scheduling-service
spec:
  selector:
    app: staff-scheduling
  ports:
  - protocol: TCP
    port: 8002
    targetPort: 8002
  type: LoadBalancer
```

#### Deploy to Kubernetes
```bash
# Create secret for database
kubectl create secret generic db-credentials \
  --from-literal=url='postgresql://user:pass@host:5432/db'

# Apply deployment
kubectl apply -f deployment.yaml

# Check status
kubectl get pods -l app=staff-scheduling
kubectl logs -f deployment/staff-scheduling-agent

# Get service URL
kubectl get service staff-scheduling-service
```

---

### Option 4: Cloud Platforms

#### AWS ECS (Elastic Container Service)

```bash
# Build and push to ECR
aws ecr get-login-password --region us-east-1 | docker login --username AWS --password-stdin <account-id>.dkr.ecr.us-east-1.amazonaws.com
docker tag staff-scheduling-agent:latest <account-id>.dkr.ecr.us-east-1.amazonaws.com/staff-scheduling:latest
docker push <account-id>.dkr.ecr.us-east-1.amazonaws.com/staff-scheduling:latest

# Create task definition (JSON)
# Create ECS service
# Configure load balancer
```

#### Google Cloud Run

```bash
# Build and push to GCR
gcloud builds submit --tag gcr.io/PROJECT-ID/staff-scheduling

# Deploy to Cloud Run
gcloud run deploy staff-scheduling \
  --image gcr.io/PROJECT-ID/staff-scheduling \
  --platform managed \
  --region us-central1 \
  --allow-unauthenticated \
  --set-env-vars DATABASE_URL="postgresql://..." \
  --memory 2Gi \
  --cpu 2
```

#### Azure Container Instances

```bash
# Create resource group
az group create --name hospital-ai --location eastus

# Deploy container
az container create \
  --resource-group hospital-ai \
  --name staff-scheduling \
  --image staff-scheduling-agent:latest \
  --dns-name-label staff-scheduling \
  --ports 8002 \
  --environment-variables \
    DATABASE_URL='postgresql://...' \
    MIN_REST_HOURS=12
```

---

## 🔧 Configuration Management

### Environment Variables

Create `.env` file:
```bash
# Database
DATABASE_URL=postgresql://postgres:postgres@localhost:5432/hospital_db

# Service
SERVICE_PORT=8002
LOG_LEVEL=INFO

# Constraints
MIN_REST_HOURS=12
SHIFT_DURATION_HOURS=8
NURSE_TO_PATIENT_RATIO=1:4

# Solver
MAX_SOLVER_TIME_SECONDS=30
```

### Secrets Management

#### Kubernetes Secrets
```bash
kubectl create secret generic staff-scheduling-secrets \
  --from-literal=db-password='secure-password' \
  --from-literal=api-key='api-key-here'
```

#### AWS Secrets Manager
```bash
aws secretsmanager create-secret \
  --name staff-scheduling/db-credentials \
  --secret-string '{"username":"postgres","password":"secure-pass"}'
```

#### Docker Secrets
```bash
echo "postgresql://user:pass@host/db" | docker secret create db_url -
```

---

## 📊 Monitoring and Observability

### Prometheus Metrics

Add to `api.py`:
```python
from prometheus_client import Counter, Histogram, generate_latest

schedule_requests = Counter('schedule_requests_total', 'Total schedule requests')
solve_time = Histogram('solve_time_seconds', 'Time to solve scheduling problem')

@app.get("/metrics")
async def metrics():
    return Response(generate_latest(), media_type="text/plain")
```

### Grafana Dashboard

```json
{
  "dashboard": {
    "title": "Staff Scheduling Agent",
    "panels": [
      {
        "title": "Solve Time",
        "targets": [{"expr": "solve_time_seconds"}]
      },
      {
        "title": "Request Rate",
        "targets": [{"expr": "rate(schedule_requests_total[5m])"}]
      }
    ]
  }
}
```

### Logging

#### Structured Logging (JSON)
```python
import json_logging

json_logging.init_fastapi(enable_json=True)
json_logging.init_request_instrument(app)
```

#### Log Aggregation (ELK Stack)
```yaml
# filebeat.yml
filebeat.inputs:
- type: docker
  containers.ids:
    - '*'
  processors:
    - add_docker_metadata: ~

output.elasticsearch:
  hosts: ["elasticsearch:9200"]
```

---

## 🔒 Security Hardening

### 1. Use Non-Root User (Already Implemented)
```dockerfile
USER scheduler
```

### 2. Enable HTTPS

#### Using Nginx Reverse Proxy
```nginx
server {
    listen 443 ssl;
    server_name staff-scheduling.hospital.com;
    
    ssl_certificate /etc/ssl/certs/cert.pem;
    ssl_certificate_key /etc/ssl/private/key.pem;
    
    location / {
        proxy_pass http://staff-scheduling:8002;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
```

### 3. Add Authentication

```python
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

security = HTTPBearer()

@app.post("/schedule")
async def schedule(
    request: ScheduleRequest,
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    verify_token(credentials.credentials)
    # ... rest of endpoint
```

### 4. Rate Limiting

```python
from slowapi import Limiter
from slowapi.util import get_remote_address

limiter = Limiter(key_func=get_remote_address)
app.state.limiter = limiter

@app.post("/schedule")
@limiter.limit("10/minute")
async def schedule(request: Request, ...):
    # ... endpoint logic
```

---

## 🚀 Performance Optimization

### 1. Connection Pooling

```python
from sqlalchemy.pool import QueuePool

engine = create_engine(
    DATABASE_URL,
    poolclass=QueuePool,
    pool_size=10,
    max_overflow=20
)
```

### 2. Caching

```python
from functools import lru_cache

@lru_cache(maxsize=100)
def solve_schedule(staff_hash, shifts_hash):
    # Cache similar problems
    pass
```

### 3. Async Database Queries

```python
from databases import Database

database = Database(DATABASE_URL)

@app.on_event("startup")
async def startup():
    await database.connect()

@app.on_event("shutdown")
async def shutdown():
    await database.disconnect()
```

---

## 📈 Scaling Strategies

### Horizontal Scaling

```yaml
# Kubernetes HPA
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: staff-scheduling-hpa
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: staff-scheduling-agent
  minReplicas: 2
  maxReplicas: 10
  metrics:
  - type: Resource
    resource:
      name: cpu
      target:
        type: Utilization
        averageUtilization: 70
```

### Load Balancing

```nginx
upstream staff_scheduling {
    least_conn;
    server staff-scheduling-1:8002;
    server staff-scheduling-2:8002;
    server staff-scheduling-3:8002;
}

server {
    location / {
        proxy_pass http://staff_scheduling;
    }
}
```

---

## 🧪 Smoke Testing After Deployment

```bash
#!/bin/bash
# smoke-test.sh

BASE_URL="http://localhost:8002"

# Test 1: Health check
echo "Testing health endpoint..."
curl -f $BASE_URL/health || exit 1

# Test 2: Simple schedule
echo "Testing schedule endpoint..."
curl -f -X POST $BASE_URL/schedule \
  -H "Content-Type: application/json" \
  -d '{
    "staff": [{"id": 1, "name": "Test", "role": "Nurse"}],
    "shifts": [{
      "id": 1,
      "start_time": "2024-01-01T08:00:00",
      "end_time": "2024-01-01T16:00:00",
      "required_nurses": 1,
      "required_doctors": 0
    }],
    "patient_forecast": {}
  }' || exit 1

echo "✓ All smoke tests passed!"
```

---

## 🔄 CI/CD Pipeline

### GitHub Actions Example

```yaml
name: Deploy Staff Scheduling Agent

on:
  push:
    branches: [main]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v2
      - name: Run tests
        run: |
          cd agents/staff_scheduling
          pip install -r requirements.txt
          python test_scheduler.py

  build:
    needs: test
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v2
      - name: Build Docker image
        run: docker build -t staff-scheduling:${{ github.sha }} .
      - name: Push to registry
        run: docker push staff-scheduling:${{ github.sha }}

  deploy:
    needs: build
    runs-on: ubuntu-latest
    steps:
      - name: Deploy to Kubernetes
        run: |
          kubectl set image deployment/staff-scheduling \
            staff-scheduling=staff-scheduling:${{ github.sha }}
```

---

## 📋 Pre-Deployment Checklist

- [ ] Environment variables configured
- [ ] Database connection tested
- [ ] SSL certificates installed (production)
- [ ] Health checks configured
- [ ] Monitoring/alerting set up
- [ ] Backup strategy in place
- [ ] Rollback plan documented
- [ ] Load testing completed
- [ ] Security scan passed
- [ ] Documentation updated

---

## 🆘 Troubleshooting

### Container won't start
```bash
# Check logs
docker logs staff-scheduling

# Common issues:
# - Missing environment variables
# - Database connection failed
# - Port already in use
```

### High memory usage
```bash
# Check resource usage
docker stats staff-scheduling

# Solution: Increase memory limit
docker update --memory 2g staff-scheduling
```

### Slow solve times
```bash
# Increase solver timeout
# Or break problem into smaller chunks
# Or add more CPU resources
```

---

## 📞 Support

For deployment issues:
1. Check logs: `docker logs -f staff-scheduling`
2. Verify health: `curl http://localhost:8002/health`
3. Run smoke tests: `./smoke-test.sh`
4. Contact DevOps team

---

**Last Updated**: November 2024  
**Version**: 1.0

