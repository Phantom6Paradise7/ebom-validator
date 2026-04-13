# EBOM Validator

Automated Teamcenter EBOM structure validation tool that detects BOM integrity issues across complex multi-level assemblies.

## Problem Solved
Engineers manually spent 4+ hours auditing BOM structures before every release — checking for missing relationships, incorrect release states, and orphaned parts. This tool reduced that to under 20 minutes (95% reduction).

## Features
- ✅ Detects missing part-to-design relationships
- ✅ Flags incorrect or incomplete release states
- ✅ Identifies orphaned components with no valid parent
- ✅ Real-time validation with job tracking
- ✅ Audit history and statistics dashboard
- ✅ Connects to Teamcenter REST API

## Tech Stack
| Layer | Technology |
|---|---|
| Backend | Python, FastAPI |
| Frontend | React.js |
| Database | Azure SQL / SQLite |
| PLM Integration | Teamcenter REST API |
| Deployment | Docker |

## Project Structure
```
ebom-validator/
├── backend/
│   ├── main.py          # FastAPI application
│   └── requirements.txt
├── frontend/
│   └── src/
│       └── App.jsx      # React dashboard
├── docs/
│   └── architecture.md
└── README.md
```

## Quick Start

### Backend
```bash
cd backend
pip install -r requirements.txt
python main.py
# API runs at http://localhost:8001
```

### Frontend
```bash
cd frontend
npm install
npm run dev
# App runs at http://localhost:5173
```

### Docker
```bash
docker-compose up
```

## Configuration
Update `backend/main.py` with your Teamcenter server details:
```python
TC_BASE_URL = "http://your-teamcenter-server:4000/tc"
TC_USERNAME = "your_username"
TC_PASSWORD = "your_password"
```

## API Endpoints
| Method | Endpoint | Description |
|---|---|---|
| POST | /api/validate | Start a new validation job |
| GET | /api/validate/{job_id} | Get validation result |
| GET | /api/history | Get audit history |
| GET | /api/stats | Get overall statistics |

## Impact
- **95% reduction** in BOM audit time (4 hours → 20 minutes)
- **5,000+ parts** validated per run
- Used in production for Fortune 500 automotive manufacturing programs

## Author
Venu Garlapati | PLM Engineer | linkedin.com/in/venugarlapati
