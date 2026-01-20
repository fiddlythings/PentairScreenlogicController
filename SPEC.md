# CLAUDE.md

This file provides guidance to AI assistants when working with this codebase.

## Project Overview

Pentair ScreenLogic Controller - A complete control system for Pentair ScreenLogic pool controllers with both a web interface and command-line tool.

## Tech Stack

- **Python 3.11** - Core language
- **Flask** - Web framework for the UI
- **ScreenLogicPy** - Library for communicating with Pentair controllers
- **Bootstrap 5** - Frontend UI framework
- **Docker** - Container deployment

## Key Components

### 1. CLI/ (Command-Line Tool)
Command-line interface for pool control.

**Location:** `CLI/poolctl.py`

**Usage:**
```bash
cd CLI && python poolctl.py --host 10.1.1.172 --port 80 status
```

**Commands:** discover, status, lights, heater, temperature, features

### 2. webapp/ (Flask Application)
Full web interface with REST API.

**Run locally:**
```bash
cd webapp
source ../venv/bin/activate
python app.py --host 10.1.1.172 --port 80 --web-port 8080
```

**Docker:**
```bash
cd webapp
docker-compose up --build
```

**API Endpoints:**
- `GET /api/status` - Full system status
- `GET /api/temperature` - Current temperatures
- `GET /api/circuits` - All circuits
- `POST /api/circuit/<id>` - Toggle circuit
- `POST /api/light/pool` - Toggle pool light
- `POST /api/light/spa` - Toggle spa light
- `POST /api/light/color` - Set light color
- `POST /api/heater/spa` - Control spa heater
- `GET /api/discover` - Network discovery
- `POST /api/connect` - Connect to controller

## Controller Configuration

- **Default Host:** 10.1.1.172
- **Default Port:** 80
- **Supported Models:** EasyTouch2 8, all ScreenLogic-enabled Pentair systems

## Async Handling Pattern

The app.py uses a persistent event loop pattern for async/sync bridging:

```python
_event_loop: Optional[asyncio.AbstractEventLoop] = None

def get_event_loop():
    global _event_loop
    if _event_loop is None or _event_loop.is_closed():
        _event_loop = asyncio.new_event_loop()
        asyncio.set_event_loop(_event_loop)
    return _event_loop

def async_to_sync(coro):
    loop = get_event_loop()
    return loop.run_until_complete(coro)
```

## Circuit State

Circuit state is determined by the `value` field:
- `value = 0` - OFF
- `value = 1` - ON

## Running Tests

```bash
cd webapp && ./test.sh
```

## Common Issues

1. **Connection timeouts** - Controller limits concurrent connections. Kill stale processes: `pkill -f python.*poolctl`
2. **Event loop errors** - Always use `async_to_sync()` wrapper, never `asyncio.run()` directly
3. **"Already connected"** - The connect endpoint returns early if already connected to same host/port

## File Structure

```
PentairScreenlogicController/
├── CLI/
│   ├── poolctl.py           # CLI tool
│   └── requirements.txt     # Python dependencies
├── webapp/
│   ├── app.py               # Flask backend
│   ├── requirements.txt     # Python dependencies
│   ├── Dockerfile
│   ├── docker-compose.yml
│   ├── test.sh              # Test script
│   ├── templates/
│   │   └── index.html       # Bootstrap 5 UI
│   └── static/
│       ├── css/style.css    # Custom styles
│       └── js/app.js        # Frontend JavaScript
├── README.md                # Project documentation
└── SPEC.md                  # This file - AI context
```
