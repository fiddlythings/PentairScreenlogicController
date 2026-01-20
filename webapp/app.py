"""
Pentair ScreenLogic Pool Controller Web Application

A Flask web app with Bootstrap 5 UI to control Pentair ScreenLogic pool systems.
Provides a modern, responsive web interface for all pool controls.

Usage:
    python app.py [--host HOST] [--port PORT] [--debug]

Or with Docker:
    docker-compose up
"""

import asyncio
import logging
import sys
import time
from datetime import datetime
from functools import wraps
from typing import Optional

from flask import Flask, jsonify, render_template, request

try:
    from screenlogicpy import ScreenLogicGateway, async_discover
except ImportError:
    print("Error: screenlogicpy not installed.")
    print("Install with: pip install screenlogicpy")
    sys.exit(1)

# Configure logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

app = Flask(__name__, template_folder="templates", static_folder="static")

# Global gateway instance
gateway: Optional[ScreenLogicGateway] = None
gateway_host = "10.1.1.172"
gateway_port = 80

# Global event loop for async operations
_event_loop: Optional[asyncio.AbstractEventLoop] = None


def async_to_sync(coro):
    """Run async code in Flask sync context using a shared event loop."""
    global _event_loop
    if _event_loop is None or _event_loop.is_closed():
        _event_loop = asyncio.new_event_loop()
        asyncio.set_event_loop(_event_loop)
    return _event_loop.run_until_complete(coro)


def require_connection(f):
    """Decorator to ensure gateway is connected."""

    @wraps(f)
    def decorated_function(*args, **kwargs):
        global gateway
        if gateway is None or not gateway.is_connected:
            return jsonify(
                {"error": "Not connected to pool controller", "connected": False}
            ), 503
        return f(*args, **kwargs)

    return decorated_function


def refresh_gateway():
    """Refresh gateway data."""
    global gateway
    if gateway and gateway.is_connected:
        try:
            async_to_sync(gateway.async_update())
            logger.debug("Gateway data refreshed successfully")
            return True
        except TimeoutError:
            logger.warning("Gateway update timed out - will retry on next request")
            return True
        except Exception as e:
            if "message code" in str(e):
                logger.warning(f"Gateway communication issue: {e}")
            else:
                logger.error(f"Error refreshing gateway: {e}")
            return False
    return False


@app.route("/")
def index():
    """Serve the main web interface."""
    return render_template("index.html", host=gateway_host, port=gateway_port)


@app.route("/api/status")
@require_connection
def api_status():
    """Get full pool status."""
    if not refresh_gateway():
        return jsonify({"error": "Failed to get status", "connected": False}), 500

    data = gateway.get_data()
    if not data:
        return jsonify({"error": "No data available", "connected": False}), 500

    status = {
        "connected": True,
        "timestamp": datetime.now().isoformat(),
        "controller": {
            "name": "ScreenLogic Controller",
            "model": getattr(gateway, "controller_model", "Unknown"),
            "version": getattr(gateway, "version", "Unknown"),
            "temperature_unit": getattr(gateway, "temperature_unit", "°F"),
            "address": f"{gateway_host}:{gateway_port}",
        },
        "temperatures": {},
        "circuits": {},
        "chemistry": {},
        "heaters": {},
    }

    # Parse body data (temperatures)
    body_data = data.get("body") or {}
    for body_id, body in body_data.items():
        if not isinstance(body, dict):
            continue
        name = body.get("name", f"Body {body_id}")
        temp = body.get("last_temperature", {})
        setpoint = body.get("heat_setpoint", {})
        heat_state = body.get("heat_state", {})
        heat_mode = body.get("heat_mode", {})

        if body_id == 0:
            status["temperatures"]["pool"] = {
                "current": temp.get("value"),
                "setpoint": setpoint.get("value"),
                "heat_mode": heat_mode.get("value"),
                "heat_state": heat_state.get("value"),
            }
        elif body_id == 1:
            status["temperatures"]["spa"] = {
                "current": temp.get("value"),
                "setpoint": setpoint.get("value"),
                "heat_mode": heat_mode.get("value"),
                "heat_state": heat_state.get("value"),
            }

    # Air temperature from controller sensor
    ctrl_data = data.get("controller") or {}
    sensors = ctrl_data.get("sensor") or {}
    for sensor_name, sensor_value in sensors.items():
        if "air" in sensor_name.lower() and isinstance(sensor_value, dict):
            status["temperatures"]["air"] = sensor_value.get("value")
            break

    # Parse circuits
    circuit_data = data.get("circuit") or {}
    for cid, circuit in circuit_data.items():
        if not isinstance(circuit, dict):
            continue
        name = circuit.get("name", f"Circuit {cid}")
        state_val = circuit.get("value", 0)
        is_on = bool(state_val)

        # Categorize circuit
        circuit_type = "feature"
        name_lower = name.lower()
        if "pool" in name_lower and "light" not in name_lower:
            circuit_type = "pool"
        elif "spa" in name_lower and "light" not in name_lower:
            circuit_type = "spa"
        elif "light" in name_lower:
            circuit_type = "light"

        status["circuits"][name] = {"id": cid, "is_on": is_on, "type": circuit_type}

    # Parse chemistry
    chem_data = data.get("intellichem") or {}
    if chem_data:
        status["chemistry"] = {
            "ph": chem_data.get("ph", {}).get("value")
            if isinstance(chem_data.get("ph"), dict)
            else chem_data.get("ph"),
            "orp": chem_data.get("orp", {}).get("value")
            if isinstance(chem_data.get("orp"), dict)
            else chem_data.get("orp"),
            "salt_ppm": chem_data.get("salt_tds_ppm", {}).get("value")
            if isinstance(chem_data.get("salt_tds_ppm"), dict)
            else chem_data.get("salt_tds_ppm"),
        }

    return jsonify(status)


@app.route("/api/temperature")
@require_connection
def api_temperature():
    """Get current temperatures."""
    if not refresh_gateway():
        return jsonify({"error": "Failed to get temperatures"}), 500

    data = gateway.get_data()
    temps = {}

    body_data = data.get("body") or {}
    for body_id, body in body_data.items():
        if not isinstance(body, dict):
            continue
        temp = body.get("last_temperature", {})
        setpoint = body.get("heat_setpoint", {})

        if body_id == 0:
            temps["pool"] = temp.get("value")
            temps["pool_setpoint"] = setpoint.get("value")
        elif body_id == 1:
            temps["spa"] = temp.get("value")
            temps["spa_setpoint"] = setpoint.get("value")

    # Air temp
    ctrl_data = data.get("controller") or {}
    sensors = ctrl_data.get("sensor") or {}
    for sensor_name, sensor_value in sensors.items():
        if "air" in sensor_name.lower() and isinstance(sensor_value, dict):
            temps["air"] = sensor_value.get("value")
            break

    return jsonify(temps)


@app.route("/api/circuits")
@require_connection
def api_circuits():
    """Get all circuits."""
    if not refresh_gateway():
        return jsonify({"error": "Failed to get circuits"}), 500

    data = gateway.get_data()
    circuits = {}

    circuit_data = data.get("circuit") or {}
    for cid, circuit in circuit_data.items():
        if not isinstance(circuit, dict):
            continue
        name = circuit.get("name", f"Circuit {cid}")
        state_val = circuit.get("value", 0)
        is_on = bool(state_val)

        name_lower = name.lower()
        circuit_type = "feature"
        if "pool" in name_lower and "light" not in name_lower:
            circuit_type = "pool"
        elif "spa" in name_lower and "light" not in name_lower:
            circuit_type = "spa"
        elif "light" in name_lower:
            circuit_type = "light"

        circuits[name] = {"id": cid, "is_on": is_on, "type": circuit_type}

    return jsonify(circuits)


@app.route("/api/circuit/<int:circuit_id>", methods=["POST"])
@require_connection
def api_toggle_circuit(circuit_id: int):
    """Toggle a circuit on/off."""
    data = request.get_json() or {}
    state = data.get("state", True)

    try:
        async_to_sync(gateway.async_set_circuit(circuit_id, 1 if state else 0))
        import time

        time.sleep(0.5)
        refresh_gateway()
        return jsonify({"success": True})
    except Exception as e:
        logger.error(f"Error toggling circuit {circuit_id}: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/api/light/pool", methods=["POST"])
@require_connection
def api_pool_light():
    """Toggle pool light."""
    data = request.get_json() or {}
    state = data.get("state", True)

    try:
        circuits = gateway.get_data().get("circuit") or {}
        for cid, circuit in circuits.items():
            circuit_name = circuit.get("name", "").lower()
            if "pool" in circuit_name and "light" in circuit_name:
                async_to_sync(gateway.async_set_circuit(cid, 1 if state else 0))
                refresh_gateway()
                return jsonify({"success": True, "circuit": circuit.get("name")})
        return jsonify({"error": "Pool light not found"}), 404
    except Exception as e:
        logger.error(f"Error toggling pool light: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/api/light/spa", methods=["POST"])
@require_connection
def api_spa_light():
    """Toggle spa light."""
    data = request.get_json() or {}
    state = data.get("state", True)

    try:
        circuits = gateway.get_data().get("circuit") or {}
        for cid, circuit in circuits.items():
            circuit_name = circuit.get("name", "").lower()
            if "spa" in circuit_name and "light" in circuit_name:
                async_to_sync(gateway.async_set_circuit(cid, 1 if state else 0))
                refresh_gateway()
                return jsonify({"success": True, "circuit": circuit.get("name")})
        return jsonify({"error": "Spa light not found"}), 404
    except Exception as e:
        logger.error(f"Error toggling spa light: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/api/light/color", methods=["POST"])
@require_connection
def api_light_color():
    """Set light color."""
    data = request.get_json() or {}
    color = data.get("color", "blue")

    color_map = {
        "blue": 13,
        "green": 14,
        "red": 15,
        "white": 16,
        "purple": 17,
        "party": 5,
        "romance": 6,
        "caribbean": 7,
        "american": 8,
        "sunset": 9,
        "royal": 10,
    }

    command = color_map.get(color.lower())
    if command is None:
        return jsonify({"error": f"Unknown color: {color}"}), 400

    try:
        async_to_sync(gateway.async_set_color_lights(command))
        refresh_gateway()
        return jsonify({"success": True, "color": color})
    except Exception as e:
        logger.error(f"Error setting light color: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/api/heater/spa", methods=["POST"])
@require_connection
def api_spa_heater():
    """Control spa heater."""
    data = request.get_json() or {}
    state = data.get("state", True)
    temperature = data.get("temperature")

    try:
        if state:
            async_to_sync(gateway.async_set_heat_mode(1, 4))  # 4 = Heater mode
            if temperature is not None:
                async_to_sync(gateway.async_set_heat_temp(1, int(temperature)))
        else:
            async_to_sync(gateway.async_set_heat_mode(1, 0))  # 0 = Off mode

        refresh_gateway()
        return jsonify({"success": True, "state": state, "temperature": temperature})
    except Exception as e:
        logger.error(f"Error controlling spa heater: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/api/feature/<path:feature_name>", methods=["POST"])
@require_connection
def api_toggle_feature(feature_name: str):
    """Toggle a feature by name."""
    data = request.get_json() or {}
    state = data.get("state", True)

    try:
        circuits = gateway.get_data().get("circuit") or {}
        feature_name_lower = feature_name.lower().replace("_", " ")

        for cid, circuit in circuits.items():
            circuit_name = circuit.get("name", "").lower()
            if feature_name_lower in circuit_name:
                async_to_sync(gateway.async_set_circuit(cid, 1 if state else 0))
                refresh_gateway()
                return jsonify(
                    {"success": True, "feature": circuit.get("name"), "state": state}
                )

        return jsonify({"error": f"Feature '{feature_name}' not found"}), 404
    except Exception as e:
        logger.error(f"Error toggling feature {feature_name}: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/api/connect", methods=["POST"])
def api_connect():
    """Connect to pool controller."""
    global gateway, gateway_host, gateway_port

    data = request.get_json() or {}
    host = data.get("host") or gateway_host or "10.1.1.172"
    port = data.get("port") or gateway_port or 80

    logger.info(f"Connect request: host={host}, port={port}")

    # Check if already connected with the same host/port
    if gateway and gateway.is_connected:
        if gateway_host == host and gateway_port == port:
            return jsonify(
                {
                    "success": True,
                    "connected": True,
                    "host": host,
                    "port": port,
                    "controller": getattr(gateway, "controller_model", "Unknown"),
                    "already_connected": True,
                }
            )
        else:
            async_to_sync(gateway.async_disconnect())
            gateway = None

    try:
        gateway = ScreenLogicGateway()
        connected = async_to_sync(gateway.async_connect(ip=host, port=port))

        if connected:
            gateway_host = host
            gateway_port = port
            return jsonify(
                {
                    "success": True,
                    "connected": True,
                    "host": host,
                    "port": port,
                    "controller": getattr(gateway, "controller_model", "Unknown"),
                }
            )
        else:
            return jsonify({"error": "Failed to connect", "connected": False}), 500
    except Exception as e:
        logger.error(f"Connection error: {e}")
        return jsonify({"error": str(e), "connected": False}), 500


@app.route("/api/disconnect", methods=["POST"])
def api_disconnect():
    """Disconnect from pool controller."""
    global gateway

    try:
        if gateway:
            async_to_sync(gateway.async_disconnect())
            gateway = None
        return jsonify({"success": True, "connected": False})
    except Exception as e:
        logger.error(f"Disconnect error: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/api/discover")
def api_discover():
    """Discover ScreenLogic controllers on the network."""
    try:
        devices = async_to_sync(async_discover())
        result = []
        for device in devices:
            result.append(
                {
                    "name": device.get("name", "Unknown"),
                    "address": device.get("ip"),
                    "port": device.get("port"),
                    "type": device.get("gtype"),
                }
            )
        return jsonify({"devices": result})
    except Exception as e:
        logger.error(f"Discovery error: {e}")
        return jsonify({"error": str(e)}), 500


def main():
    """Main entry point."""
    import argparse

    parser = argparse.ArgumentParser(description="Pentair ScreenLogic Web Controller")
    parser.add_argument("--host", default="10.1.1.172", help="Pool controller IP")
    parser.add_argument("--port", type=int, default=80, help="Pool controller port")
    parser.add_argument("--web-port", type=int, default=8080, help="Web server port")
    parser.add_argument("--debug", action="store_true", help="Enable debug mode")

    args = parser.parse_args()

    global gateway, gateway_host, gateway_port
    gateway_host = args.host
    gateway_port = args.port

    logger.info(f"Connecting to {gateway_host}:{gateway_port}...")
    try:
        gateway = ScreenLogicGateway()
        connected = async_to_sync(
            gateway.async_connect(ip=gateway_host, port=gateway_port)
        )
        if connected:
            logger.info("Connected successfully")
        else:
            logger.warning(
                "Could not connect to controller - will connect on first request"
            )
    except Exception as e:
        logger.warning(f"Initial connection failed: {e}")

    app.run(host="0.0.0.0", port=args.web_port, debug=args.debug)


if __name__ == "__main__":
    main()
