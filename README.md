> **Disclaimer:** This is AI generated code created as part of a model comparison but works well enough I figured I'd share it. YMMV, use entirely at your own risk, and don't expect fixes. I included spec files that should be sufficient for you to regenerate it yourself from scratch.

# Pentair ScreenLogic Controller

A complete control system for Pentair ScreenLogic pool controllers with both a web interface and command-line tool.

## Features

- **Web Interface**: Modern Bootstrap 5 dashboard to control all pool features
- **CLI Tool**: Command-line interface for quick pool status and control
- **Full Control**: Temperatures, lights, heaters, circuits, and features
- **Docker Support**: Run as a container with Docker Compose

## Projects

### 1. Web Application (`webapp/`)

Flask-based web interface with REST API.

**Features:**
- Real-time dashboard with temperature display
- Light control with color selection
- Circuit toggle for all pool features
- Spa/pool heater control
- Network discovery
- Mobile-responsive design

**Quick Start:**
```bash
cd webapp
python app.py --host 10.1.1.172 --port 80 --web-port 8080
# Open http://localhost:8080
```

**Docker:**
```bash
cd webapp
docker-compose up --build
```

---

### 2. CLI Tool (`poolctl.py`)

Python command-line tool for quick status checks and control.

**Commands:**
- `discover` - Find controllers on the network
- `status` - Show current pool/spa status
- `lights` - Control pool and spa lights
- `heater` - Control heater on/off
- `temperature` - Show current temperatures
- `features` - List all circuit features

**Quick Start:**
```bash
python poolctl.py --host 10.1.1.172 --port 80 status
python poolctl.py --host 10.1.1.172 --port 80 lights on
python poolctl.py --host 10.1.1.172 --port 80 temperature
```

---

## Installation

### Prerequisites

- Python 3.11+
- Pentair ScreenLogic controller on the network

### Python Dependencies

```bash
pip install screenlogicpy
# For web app also:
pip install flask
```

---

## Controller Configuration

Default connection settings:
- **Host:** 10.1.1.172
- **Port:** 80 (or 1444 for some models)

Compatible with:
- EasyTouch2 8
- All ScreenLogic-enabled Pentair systems

---

## API Endpoints

The web app exposes a REST API:

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/status` | GET | Full system status |
| `/api/temperature` | GET | Current temperatures |
| `/api/circuits` | GET | All circuits |
| `/api/circuit/<id>` | POST | Toggle circuit |
| `/api/light/pool` | POST | Toggle pool light |
| `/api/light/spa` | POST | Toggle spa light |
| `/api/light/color` | POST | Set light color |
| `/api/heater/spa` | POST | Control spa heater |
| `/api/discover` | GET | Network discovery |
| `/api/connect` | POST | Connect to controller |

---

## License

MIT License
