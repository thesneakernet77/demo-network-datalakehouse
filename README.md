# Network Data Lakehouse

An AI-powered telecommunications network monitoring and autonomous self-healing platform. This application simulates a Network Operations Center (NOC) with 1000+ cell towers across 6 global regions, real-time KPI metrics, automated anomaly detection, and autonomous remediation using Claude AI integration.

![Architecture](docs/architecture-overview.png)

## Table of Contents

- [Features](#features)
- [Architecture](#architecture)
- [Data Model](#data-model)
- [Scaling Mathematics](#scaling-mathematics)
- [Setup](#setup)
  - [Cloudera AI Deployment](#cloudera-ai-deployment)
  - [Local Development](#local-development)
- [Configuration](#configuration)
- [API Reference](#api-reference)
- [AI Integration](#ai-integration)
- [Contributing](#contributing)

---

## Features

### Real-Time Network Monitoring
- **1000+ Cell Towers** across 6 global regions (North America, South America, Europe, Africa, Asia, Oceania)
- **20+ KPI Metrics** per tower including call success rates, latency, throughput, and hardware telemetry
- **Interactive Global Map** with tower clustering, status visualization, and drill-down capabilities
- **Live Dashboard** with real-time charts, alerts panel, and network health overview

### AI-Powered Analysis
- **Claude AI Integration** for intelligent anomaly detection and root cause analysis
- **Multi-Source Sensor Analysis** combining equipment, antenna, and environmental data
- **Confidence Scoring** for AI recommendations with explainable reasoning
- **Hardware Manual Lookup** for manufacturer-specific troubleshooting guidance

### Autonomous Self-Healing
- **Automated Remediation Actions** including load balancing, parameter optimization, and cell reboots
- **Step-by-Step Workflow Tracking** with real-time progress visualization
- **Action Lifecycle Management** (PENDING → IN_PROGRESS → COMPLETED/FAILED)
- **Effectiveness Scoring** to measure remediation success

### Enterprise Features
- **Tiered Data Retention** with automatic rollup (raw → 1min → 5min → hourly → daily)
- **PostgreSQL Backend** for high-performance analytical queries
- **Slack Integration** for critical alert notifications
- **Role-Based Access Control** ready architecture

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                         Client Browser                               │
│                    React + TypeScript + Vite                         │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐              │
│  │  Global Map  │  │  Dashboard   │  │  AI Insights │              │
│  │  (Leaflet)   │  │  (Recharts)  │  │   Panel      │              │
│  └──────────────┘  └──────────────┘  └──────────────┘              │
│                                                                      │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │                    Frontend Services                          │  │
│  │  memoryStore.ts │ apiClient.ts │ aiAgentService.ts           │  │
│  │  healingEngine.ts │ llmService.ts │ autonomousExecutor.ts    │  │
│  └──────────────────────────────────────────────────────────────┘  │
│                                                                      │
└──────────────────────────────┬──────────────────────────────────────┘
                               │ HTTP REST API
                               ▼
┌─────────────────────────────────────────────────────────────────────┐
│                     FastAPI Backend (Python)                         │
│                         Port 8000/8100                               │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│  ┌──────────────────┐  ┌──────────────────┐  ┌─────────────────┐   │
│  │   REST API       │  │  Background      │  │  Data           │   │
│  │   Endpoints      │  │  Generator       │  │  Retention      │   │
│  │   /api/v1/*      │  │  (5-sec cycle)   │  │  Service        │   │
│  └──────────────────┘  └──────────────────┘  └─────────────────┘   │
│                                                                      │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │                    SQLAlchemy ORM                             │  │
│  │  CellTower │ KPIMetrics │ Alert │ SelfHealingAction          │  │
│  └──────────────────────────────────────────────────────────────┘  │
│                                                                      │
└──────────────────────────────┬──────────────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────────┐
│                       PostgreSQL Database                            │
│                         telco_data                                   │
│                                                                      │
│  Raw KPIs (5-sec) → 1-min → 5-min → Hourly → Daily aggregates      │
└─────────────────────────────────────────────────────────────────────┘
```

### Component Overview

| Component | Technology | Purpose |
|-----------|------------|---------|
| Frontend | React 18, TypeScript, Vite | Interactive UI, maps, charts |
| Backend | FastAPI, Python 3.10+ | REST API, data generation |
| Database | PostgreSQL | High-performance analytical storage |
| AI | Claude API (Anthropic) | Anomaly analysis, recommendations |
| Maps | Leaflet, React-Leaflet | Global tower visualization |
| Charts | Recharts | Real-time data visualization |

---

## Data Model

### Primary Entities

#### Cell Tower
```
tower_id         : TWR-{region}-{index}  (e.g., TWR-01-0042)
geographic_region: USA | UK | EUROPE | AFRICA | MIDDLE_EAST | APAC | AUSTRALIA_NZ
status           : HEALTHY | DEGRADED | OUTAGE | MAINTENANCE
technology       : [4G, 5G] (array)
manufacturer     : Ericsson | Nokia | Huawei | Samsung | ZTE | NEC
site_type        : Macro (65%) | Micro (20%) | Small Cell (10%) | Indoor DAS (4%) | Femtocell (1%)
```

#### KPI Metrics (per tower, every 5 seconds)
```
call_setup_success_rate : 95-100%
call_drop_rate          : 0-5%
handover_success_rate   : 95-100%
avg_latency             : 10-100ms
throughput_mbps         : 10-1000 Mbps
packet_loss_rate        : 0-2%
cpu_utilization         : 20-90%
memory_utilization      : 30-80%
temperature             : 25-75°C
active_users            : 0-500
```

#### Alerts
```
type     : CELL_OUTAGE | DEGRADED_SERVICE | HIGH_CALL_DROP | CONGESTION |
           EQUIPMENT_FAILURE | HANDOVER_ISSUES | HIGH_LATENCY | PACKET_LOSS |
           HIGH_CPU_USAGE | HIGH_MEMORY_USAGE | HIGH_TEMPERATURE
severity : CRITICAL | WARNING | INFO
status   : ACTIVE | ACKNOWLEDGED | RESOLVED
```

#### Self-Healing Actions
```
action_type : LOAD_BALANCE | PARAMETER_OPTIMIZATION | CELL_REBOOT |
              TRAFFIC_REROUTING | ANTENNA_ADJUSTMENT | TICKET_CREATION |
              NEIGHBOR_CELL_EXPANSION
status      : PENDING | IN_PROGRESS | COMPLETED | FAILED
```

### Tiered Data Retention

The system implements automatic data rollup to manage storage efficiently:

| Tier | Granularity | Retention | Records/Tower/Day |
|------|-------------|-----------|-------------------|
| Raw | 5 seconds | 1 hour | 17,280 |
| 1-minute | 1 minute | 6 hours | 1,440 |
| 5-minute | 5 minutes | 24 hours | 288 |
| Hourly | 1 hour | 7 days | 24 |
| Daily | 1 day | 30 days | 1 |

---

## Scaling Mathematics

Understanding the data volume is critical for capacity planning.

### Base Generation Rate

```
Towers (N)           = 1,000 (default, configurable)
KPI Interval         = 5 seconds
Alert Probability    = 0.2% per tower per cycle
```

### KPI Data Volume

**Per Cycle (5 seconds):**
```
KPI Records = N towers × 1 record = 1,000 records
```

**Per Hour:**
```
Cycles/hour = 3600s / 5s = 720 cycles
KPIs/hour   = 1,000 × 720 = 720,000 records
```

**Per Day (raw, before retention):**
```
KPIs/day = 720,000 × 24 = 17,280,000 records
```

### Storage Estimates

Each KPI record is approximately **200 bytes**:

| Timeframe | Records | Raw Storage | With Retention |
|-----------|---------|-------------|----------------|
| 1 Hour | 720,000 | 144 MB | 144 MB |
| 1 Day | 17.28M | 3.5 GB | ~500 MB |
| 7 Days | 120.96M | 24.2 GB | ~1.5 GB |
| 30 Days | 518.4M | 103.7 GB | ~3 GB |

**With tiered retention, storage is reduced by ~97%**

### Scaling to Larger Deployments

| Towers | KPIs/Day | Raw Storage/Day | With Retention |
|--------|----------|-----------------|----------------|
| 1,000 | 17.3M | 3.5 GB | 500 MB |
| 5,000 | 86.4M | 17.3 GB | 2.5 GB |
| 10,000 | 172.8M | 34.6 GB | 5 GB |
| 50,000 | 864M | 172.8 GB | 25 GB |
| 100,000 | 1.73B | 345.6 GB | 50 GB |

### Alert & Action Volume

**Alerts per day (0.2% probability):**
```
Alerts/cycle = 1,000 × 0.002 = 2 alerts (average)
Alerts/day   = 2 × 720 × 24 = 34,560 alerts
```

**Actions per day (1:1 with alerts):**
```
Actions/day = ~34,560 actions
```

### Memory Requirements

| Component | Memory Usage |
|-----------|--------------|
| Frontend (React) | 100-300 MB |
| Backend (FastAPI) | 200-500 MB |
| PostgreSQL (active) | 500 MB - 2 GB |
| Background tasks | 100-200 MB |
| **Total (1K towers)** | **1-3 GB** |

For 10K+ towers, recommend **8+ GB RAM**.

### CPU Requirements

| Workload | vCPUs |
|----------|-------|
| Minimal (1K towers) | 2 |
| Standard (5K towers) | 4 |
| Large (10K+ towers) | 8+ |

---

## Setup

### Cloudera AI Deployment

Deploy as a Cloudera Machine Learning (CML) Application with one click.

#### Prerequisites
- Cloudera Machine Learning workspace with Python 3.10+ runtime
- Node.js 22+ available in the environment (for frontend build)
- (Optional) Anthropic API key for Claude AI features

#### Deploy from AMP Catalog

1. Navigate to your CML workspace
2. Click **New Project** → **AMPs**
3. Paste the repository URL
4. Click **Create Project** → **Configure Project**
5. Set environment variables (optional):
   - `ANTHROPIC_API_KEY`: Your Claude API key
6. Click **Launch**

The AMP will automatically:
1. Install Python dependencies
2. Build the React frontend
3. Initialize the PostgreSQL database
4. Start the unified application on port 8100

#### Manual CML Deployment

```bash
# Clone repository
git clone <repository-url>
cd amp-self-healing-network

# Run setup scripts
python cml/install_python_deps.py
python cml/build_frontend.py
python cml/init_database.py

# Start application
python cml/start_app.py
```

#### CML Application Configuration

The `.project-metadata.yaml` configures:
- **Runtime**: Python 3.10, PBJ Workbench
- **Resources**: 2 CPU, 8 GB Memory
- **Port**: 8100 (bound to 127.0.0.1)
- **Subdomain**: `telco-noc`

---

### Local Development

#### Prerequisites

- **Python 3.10+**
- **Node.js 22+** and npm
- **Git**

#### Quick Start

```bash
# Clone and enter directory
git clone <repository-url>
cd amp-network-datalakehouse

# Install all dependencies and start services
python 02_application/start.py
```

This starts:
- **Frontend**: http://localhost:8100
- **Backend**: http://localhost:8000
- **API Docs**: http://localhost:8000/docs

#### Service Management

```bash
python 02_application/start.py   # Start all services
python 02_application/stop.py    # Stop all services
```

#### Development Commands

```bash
# Frontend
npm run dev          # Start dev server with HMR
npm run build        # Production build
npm run lint         # Run ESLint
npm run preview      # Preview production build

# Backend
cd backend
uvicorn app.main:app --reload  # Development with auto-reload
```

---

## Configuration

### Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `CDSW_APP_PORT` | 8100 | Application port (CML) |
| `PORT` | 8000 | Application port (local) |
| `ANTHROPIC_API_KEY` | - | Claude API key for AI features |
| `SLACK_WEBHOOK_URL` | - | Slack webhook for notifications |
| `DATABASE_URL` | `postgresql://user:pass@localhost/telco_data` | Database connection |

### Backend Configuration

Edit `backend/app/config.py`:

```python
class Settings(BaseSettings):
    API_V1_STR: str = "/api/v1"
    PROJECT_NAME: str = "Network Data Lakehouse"
    DATABASE_URL: str = "postgresql://user:pass@localhost/telco_data"

    # Data Generation
    TOTAL_TOWERS: int = 1000          # Number of towers to generate
    KPI_GENERATION_INTERVAL: int = 5   # Seconds between KPI generation

    # Pagination
    DEFAULT_PAGE_SIZE: int = 100
    MAX_PAGE_SIZE: int = 1000
```

### Frontend Configuration

The frontend reads backend URL from `src/services/systemSettingsService.ts`:

```typescript
// Default backend URL (proxied in development)
const DEFAULT_BACKEND_URL = '';  // Uses Vite proxy
```

---

## API Reference

### Base URL
- **Development**: `http://localhost:8000/api/v1`
- **CML**: `https://<workspace>.<subdomain>.<domain>/api/v1`

### Endpoints

#### Towers
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/towers` | List all towers (paginated) |
| GET | `/towers/{id}` | Get tower by ID |
| POST | `/generate/towers` | Generate tower data |

#### KPIs
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/kpis` | List KPI metrics |
| GET | `/kpis/aggregated` | Get aggregated KPIs for charts |
| POST | `/generate/kpis` | Generate KPI data |
| POST | `/generate/historical-kpis` | Generate historical data |

#### Alerts
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/alerts` | List alerts |
| POST | `/generate/alerts` | Generate alerts |

#### Actions
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/actions` | List self-healing actions |
| POST | `/generate/actions` | Generate actions |
| POST | `/actions/cleanup` | Clean old actions |

#### System
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/health` | Health check |
| GET | `/stats` | Database statistics |
| GET | `/system/status` | System status |
| POST | `/system/pause` | Pause data generation |
| POST | `/system/resume` | Resume data generation |

#### LLM Configuration
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/llm/config` | Get LLM configuration |
| POST | `/llm/config` | Create/update LLM config |
| DELETE | `/llm/config` | Delete LLM config |

### Example Requests

```bash
# Get towers in Europe
curl "http://localhost:8000/api/v1/towers?region=EUROPE&limit=10"

# Get aggregated KPIs for last 7 days
curl "http://localhost:8000/api/v1/kpis/aggregated?days=7&granularity=hourly"

# Get active critical alerts
curl "http://localhost:8000/api/v1/alerts?severity=CRITICAL&status=ACTIVE"

# Pause data generation
curl -X POST "http://localhost:8000/api/v1/system/pause"
```

---

## AI Integration

### Claude API Setup

1. Get an API key from [Anthropic Console](https://console.anthropic.com/)
2. Set environment variable:
   ```bash
   export ANTHROPIC_API_KEY=your-key-here
   ```
3. Or configure via UI: Settings → AI Configuration

### AI Capabilities

**Anomaly Analysis:**
- Multi-source sensor data correlation
- Root cause identification with confidence scoring
- Historical pattern comparison

**Recommendations:**
- Prioritized action suggestions
- Hardware manual integration for manufacturer-specific guidance
- Impact assessment for proposed changes

**Autonomous Execution:**
- Multi-step remediation workflows
- Progress tracking and rollback capabilities
- Effectiveness measurement

### Prompt Engineering

The AI agent uses specialized prompts in `src/services/aiAgentService.ts`:

```typescript
const systemPrompt = `You are an expert telecommunications network analyst
specializing in cellular network operations. Your role is to analyze network
alerts, identify root causes, and recommend corrective actions.`;
```

---

## Troubleshooting

### Common Issues

**Port already in use:**
```bash
python 02_application/stop.py
lsof -i :8000  # Find process
kill -9 <PID>  # Kill if needed
```

**Database connection issues:**
```bash
# Check PostgreSQL is running
systemctl status postgresql
# Restart if needed
systemctl restart postgresql
```

**Frontend not connecting to backend:**
- Check Vite proxy in `vite.config.ts`
- Verify backend is running on port 8000
- Check browser console for CORS errors

**CML deployment fails:**
- Ensure Node.js is available in runtime
- Check `frontend.log` and `backend.log`
- Verify environment variables are set

---

## Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit changes (`git commit -m 'Add amazing feature'`)
4. Push to branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

### Code Style

- **Python**: Follow PEP 8, use type hints
- **TypeScript**: Use strict mode, prefer interfaces over types
- **Commits**: Use conventional commits format

---

## License

This project is licensed under the Apache 2.0 License - see the [LICENSE](LICENSE) file for details.

---

## Acknowledgments

- **Cloudera** - CML/AMP platform
- **Anthropic** - Claude AI integration
- **PostgreSQL** - High-performance relational database
- **React/Vite** - Modern frontend tooling
