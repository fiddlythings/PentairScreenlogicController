#!/usr/bin/env python3
"""
Pentair ScreenLogic Pool Controller CLI

A command-line tool to control Pentair ScreenLogic pool systems via local API.
Provides commands for lights, heaters, temperature monitoring, and feature control.

Usage:
    source venv/bin/activate && python poolctl.py [command] [options]

Commands:
    discover      - Discover ScreenLogic units on network
    status        - Show status of all equipment
    lights        - Control pool and spa lights
    heater        - Control spa heater
    temperature   - Check temperatures
    features      - Control auxiliary features
"""

import argparse
import asyncio
import sys
from datetime import datetime
from typing import Optional

try:
    from screenlogicpy import ScreenLogicGateway, async_discover
    from screenlogicpy.const.data import DEVICE, VALUE
except ImportError:
    print("Error: screenlogicpy not installed.")
    print("Please install it with: pip install screenlogicpy")
    print("Or use the included virtual environment:")
    print("  source venv/bin/activate && pip install screenlogicpy")
    sys.exit(1)


class PoolController:
    """High-level pool controller interface using screenlogicpy."""

    def __init__(self, host: str, port: int = 1444):
        self.host = host
        self.port = port
        self.gateway: Optional[ScreenLogicGateway] = None
        self.connected = False

    async def connect(self) -> bool:
        """Connect to the pool controller."""
        try:
            self.gateway = ScreenLogicGateway()
            connected = await self.gateway.async_connect(ip=self.host, port=self.port)
            if connected:
                self.connected = True
                await self.gateway.async_update()
            return connected
        except Exception as e:
            print(f"Connection error: {e}", file=sys.stderr)
            return False

    async def disconnect(self):
        """Disconnect from the pool controller."""
        if self.gateway and self.connected:
            await self.gateway.async_disconnect()
            self.connected = False

    async def refresh(self):
        """Refresh data from controller."""
        if self.gateway:
            await self.gateway.async_update()

    def get_data(self, device: str = None):
        """Get data from controller."""
        if self.gateway:
            if device:
                return self.gateway.get_data(device)
            return self.gateway.get_data()
        return {}

    async def get_status(self) -> dict:
        """Get complete status of all equipment."""
        await self.refresh()
        data = self.get_data()

        if not data:
            return {}

        status = {
            "timestamp": datetime.now().isoformat(),
            "controller": {},
            "temperatures": {},
            "circuits": {},
            "chemistry": {},
            "heaters": {},
        }

        # Controller info
        if "controller" in data:
            ctrl = data["controller"]
            status["controller"] = {
                "model": self.gateway.controller_model if self.gateway else "Unknown",
                "version": self.gateway.version if self.gateway else "Unknown",
                "temperature_unit": self.gateway.temperature_unit
                if self.gateway
                else "°F",
                "address": f"{self.host}:{self.port}",
            }

        # Temperatures (from body data)
        if "body" in data:
            bodies = data["body"]
            for body_id, body in bodies.items():
                name = body.get("name", f"Body {body_id}")
                temp = body.get("last_temperature", {})
                setpoint = body.get("heat_setpoint", {})

                if body_id == 0:
                    status["temperatures"]["pool_temp"] = temp.get("value")
                    status["temperatures"]["pool_setpoint"] = setpoint.get("value")
                    status["temperatures"]["pool_heat_mode"] = body.get(
                        "heat_mode", {}
                    ).get("value")
                elif body_id == 1:
                    status["temperatures"]["spa_temp"] = temp.get("value")
                    status["temperatures"]["spa_setpoint"] = setpoint.get("value")
                    status["temperatures"]["spa_heat_mode"] = body.get(
                        "heat_mode", {}
                    ).get("value")

        # Air temperature from sensor data
        if "controller" in data and "sensor" in data["controller"]:
            sensors = data["controller"]["sensor"]
            for sensor_name, sensor_value in sensors.items():
                if "air" in sensor_name.lower():
                    status["temperatures"]["air_temp"] = (
                        sensor_value.get("value")
                        if isinstance(sensor_value, dict)
                        else sensor_value
                    )

        # Circuits
        if "circuit" in data:
            for cid, circuit in data["circuit"].items():
                name = circuit.get("name", f"Circuit {cid}")
                state_val = circuit.get("value", 0)
                status["circuits"][name] = {
                    "id": cid,
                    "state": state_val,
                    "is_on": bool(state_val & 0x80) if state_val else False,
                    "function": circuit.get("function"),
                    "interface": circuit.get("interface"),
                }

        # Chemistry
        if "intellichem" in data:
            chem = data["intellichem"]
            status["chemistry"] = {
                "ph": chem.get("ph", {}).get("value")
                if isinstance(chem.get("ph"), dict)
                else chem.get("ph"),
                "orp": chem.get("orp", {}).get("value")
                if isinstance(chem.get("orp"), dict)
                else chem.get("orp"),
                "salt_ppm": chem.get("salt_tds_ppm", {}).get("value")
                if isinstance(chem.get("salt_tds_ppm"), dict)
                else chem.get("salt_tds_ppm"),
            }

        # Heaters (from body heat_state)
        if "body" in data:
            for body_id, body in data["body"].items():
                name = body.get("name", f"Heater {body_id}")
                heat_state = body.get("heat_state", {})
                status["heaters"][name] = {
                    "state": heat_state.get("value"),
                    "is_on": bool(heat_state.get("value", 0) & 0x80),
                    "heat_mode": body.get("heat_mode", {}).get("value"),
                }

        return status

    async def get_temperatures(self) -> dict:
        """Get current temperatures."""
        await self.refresh()
        data = self.get_data()

        temps = {}

        if "body" in data:
            for body_id, body in data["body"].items():
                temp = body.get("last_temperature", {})
                setpoint = body.get("heat_setpoint", {})

                if body_id == 0:
                    temps["pool"] = temp.get("value")
                    temps["pool_setpoint"] = setpoint.get("value")
                elif body_id == 1:
                    temps["spa"] = temp.get("value")
                    temps["spa_setpoint"] = setpoint.get("value")

        # Air temp
        if "controller" in data and "sensor" in data["controller"]:
            sensors = data["controller"]["sensor"]
            for sensor_name, sensor_value in sensors.items():
                if "air" in sensor_name.lower():
                    temps["air"] = (
                        sensor_value.get("value")
                        if isinstance(sensor_value, dict)
                        else sensor_value
                    )

        return temps

    async def get_circuits(self) -> dict:
        """Get all circuits and their states."""
        await self.refresh()
        data = self.get_data()

        circuits = {}

        if "circuit" in data:
            for cid, circuit in data["circuit"].items():
                name = circuit.get("name", f"Circuit {cid}")
                state_val = circuit.get("value", 0)
                circuits[name] = {
                    "id": cid,
                    "state": state_val,
                    "is_on": bool(state_val & 0x80) if state_val else False,
                }

        return circuits

    async def toggle_pool_lights(self, on: bool = True) -> bool:
        """Toggle pool lights on or off."""
        if not self.gateway:
            return False

        try:
            circuits = await self.get_circuits()
            for name, info in circuits.items():
                if "pool" in name.lower() and "light" in name.lower():
                    await self.set_circuit_state(info["id"], on)
                    return True
            return False
        except Exception as e:
            print(f"Error toggling pool lights: {e}", file=sys.stderr)
            return False

        try:
            circuits = await self.get_circuits()
            for name, info in circuits.items():
                if "pool" in name.lower() and "light" in name.lower():
                    return await self.set_circuit_state(info["id"], on)
            return False
        except Exception as e:
            print(f"Error toggling pool lights: {e}", file=sys.stderr)
            return False

    async def toggle_spa_lights(self, on: bool = True) -> bool:
        """Toggle spa lights on or off."""
        if not self.gateway:
            return False

        try:
            circuits = await self.get_circuits()
            for name, info in circuits.items():
                if "spa" in name.lower() and "light" in name.lower():
                    return await self.set_circuit_state(info["id"], on)
            return False
        except Exception as e:
            print(f"Error toggling spa lights: {e}", file=sys.stderr)
            return False

    async def set_light_color(self, color: str) -> bool:
        """Set light to a specific color."""
        if not self.gateway:
            return False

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
            print(f"Unknown color: {color}", file=sys.stderr)
            print(f"Available colors: {', '.join(color_map.keys())}", file=sys.stderr)
            return False

        try:
            return await self.gateway.async_set_color_lights(command)
        except Exception as e:
            print(f"Error setting light color: {e}", file=sys.stderr)
            return False

    async def turn_on_spa_heater(self, temperature: Optional[int] = None) -> bool:
        """Turn on spa heater."""
        if not self.gateway:
            return False

        try:
            await self.refresh()
            # Set heat mode to heater for spa (body 1)
            await self.gateway.async_set_heat_mode(1, 4)  # 4 = Heater mode

            if temperature is not None:
                await self.gateway.async_set_heat_temp(1, temperature)

            return True
        except Exception as e:
            print(f"Error turning on spa heater: {e}", file=sys.stderr)
            return False

    async def turn_off_spa_heater(self) -> bool:
        """Turn off spa heater."""
        if not self.gateway:
            return False

        try:
            await self.gateway.async_set_heat_mode(1, 0)  # 0 = Off mode
            return True
        except Exception as e:
            print(f"Error turning off spa heater: {e}", file=sys.stderr)
            return False

    async def set_spa_temperature(self, temperature: int) -> bool:
        """Set spa heater temperature."""
        if not self.gateway:
            return False

        try:
            return await self.gateway.async_set_heat_temp(1, temperature)
        except Exception as e:
            print(f"Error setting spa temperature: {e}", file=sys.stderr)
            return False

    async def set_pool_temperature(self, temperature: int) -> bool:
        """Set pool heater temperature."""
        if not self.gateway:
            return False

        try:
            return await self.gateway.async_set_heat_temp(0, temperature)
        except Exception as e:
            print(f"Error setting pool temperature: {e}", file=sys.stderr)
            return False

    async def set_circuit_state(self, circuit_id: int, state: bool) -> bool:
        """Turn a circuit on or off."""
        if not self.gateway:
            return False

        try:
            on_off = 1 if state else 0
            return await self.gateway.async_set_circuit(circuit_id, on_off)
        except Exception as e:
            print(f"Error setting circuit state: {e}", file=sys.stderr)
            return False

    async def turn_on_feature(self, feature_name: str) -> bool:
        """Turn on an auxiliary feature by name."""
        circuits = await self.get_circuits()

        for name, info in circuits.items():
            if feature_name.lower() in name.lower():
                return await self.set_circuit_state(info["id"], True)

        print(f"Feature '{feature_name}' not found", file=sys.stderr)
        print(f"Available features: {', '.join(circuits.keys())}", file=sys.stderr)
        return False

    async def turn_off_feature(self, feature_name: str) -> bool:
        """Turn off an auxiliary feature by name."""
        circuits = await self.get_circuits()

        for name, info in circuits.items():
            if feature_name.lower() in name.lower():
                return await self.set_circuit_state(info["id"], False)

        print(f"Feature '{feature_name}' not found", file=sys.stderr)
        print(f"Available features: {', '.join(circuits.keys())}", file=sys.stderr)
        return False


async def discover_units() -> list:
    """Discover ScreenLogic units on the local network."""
    devices = []
    try:
        found = await async_discover()
        for device in found:
            devices.append(
                {
                    "name": device.get("name", "Unknown"),
                    "address": device.get("ip"),
                    "port": device.get("port"),
                    "type": device.get("gtype"),
                    "subtype": device.get("gsubtype"),
                }
            )
    except Exception as e:
        print(f"Discovery error: {e}", file=sys.stderr)
    return devices


def print_status_table(status: dict):
    """Print status in a formatted table."""
    print("\n" + "=" * 60)
    print("PENTAIR SCREENLOGIC POOL STATUS")
    print("=" * 60)
    print(f"Timestamp: {status.get('timestamp', 'N/A')}")

    # Controller info
    ctrl = status.get("controller", {})
    if ctrl:
        print("-" * 60)
        print(f"Controller: {ctrl.get('model', 'Unknown')}")
        print(f"Version:    {ctrl.get('version', 'Unknown')}")
        print(f"Address:    {ctrl.get('address', 'N/A')}")
        print(f"Units:      {ctrl.get('temperature_unit', '°F')}")

    # Temperatures
    temps = status.get("temperatures", {})
    if temps:
        print("\nTEMPERATURES")
        print("-" * 30)
        unit = ctrl.get("temperature_unit", "°F") if ctrl else "°F"
        print(f"  Air Temperature:  {temps.get('air_temp', 'N/A'):>5}{unit}")
        print(f"  Pool Temperature: {temps.get('pool_temp', 'N/A'):>5}{unit}")
        print(f"  Spa Temperature:  {temps.get('spa_temp', 'N/A'):>5}{unit}")
        print(f"  Pool Setpoint:    {temps.get('pool_setpoint', 'N/A'):>5}{unit}")
        print(f"  Spa Setpoint:     {temps.get('spa_setpoint', 'N/A'):>5}{unit}")

    # Chemistry
    chem = status.get("chemistry", {})
    if chem:
        print("\nWATER CHEMISTRY")
        print("-" * 30)
        ph = chem.get("ph")
        orp = chem.get("orp")
        salt = chem.get("salt_ppm")
        print(f"  pH:      {f'{ph:.2f}' if ph else 'N/A'}")
        print(f"  ORP:     {f'{orp} mV' if orp else 'N/A'}")
        print(f"  Salt:    {f'{salt} PPM' if salt else 'N/A'}")

    # Circuits
    circuits = status.get("circuits", {})
    if circuits:
        print("\nCIRCUITS / FEATURES")
        print("-" * 30)

        # Group circuits
        pool_circuits = []
        spa_circuits = []
        light_circuits = []
        feature_circuits = []

        for name, info in circuits.items():
            circuit_info = (name, info.get("is_on", False))
            name_lower = name.lower()

            if "pool" in name_lower and "light" not in name_lower:
                pool_circuits.append(circuit_info)
            elif "spa" in name_lower and "light" not in name_lower:
                spa_circuits.append(circuit_info)
            elif "light" in name_lower:
                light_circuits.append(circuit_info)
            else:
                feature_circuits.append(circuit_info)

        if pool_circuits:
            print("  Pool Circuits:")
            for name, is_on in pool_circuits:
                status_str = "ON" if is_on else "off"
                print(f"    {name:20s}: [{status_str:>3}]")

        if spa_circuits:
            print("  Spa Circuits:")
            for name, is_on in spa_circuits:
                status_str = "ON" if is_on else "off"
                print(f"    {name:20s}: [{status_str:>3}]")

        if light_circuits:
            print("  Light Circuits:")
            for name, is_on in light_circuits:
                status_str = "ON" if is_on else "off"
                print(f"    {name:20s}: [{status_str:>3}]")

        if feature_circuits:
            print("  Feature Circuits:")
            for name, is_on in feature_circuits:
                status_str = "ON" if is_on else "off"
                print(f"    {name:20s}: [{status_str:>3}]")

    # Heaters
    heaters = status.get("heaters", {})
    if heaters:
        print("\nHEATERS")
        print("-" * 30)
        heat_modes = {
            0: "Off",
            1: "Solar",
            2: "Solar Pref",
            3: "Heat Pump",
            4: "Heater",
            5: "Don't Chg",
        }
        for name, info in heaters.items():
            status_str = "ON" if info.get("is_on", False) else "off"
            mode = info.get("heat_mode", 0)
            mode_str = heat_modes.get(mode, f"Mode {mode}")
            print(f"  {name:20s}: [{status_str:>3}] ({mode_str})")

    print("\n" + "=" * 60)


async def handle_lights(args, controller: PoolController):
    """Handle light control commands."""
    if args.discovery:
        colors = [
            ("blue", "Solid blue"),
            ("green", "Solid green"),
            ("red", "Solid red"),
            ("white", "Solid white"),
            ("purple", "Solid purple"),
            ("party", "Party light show"),
            ("romance", "Romance light show"),
            ("caribbean", "Caribbean light show"),
            ("american", "American light show"),
            ("sunset", "Sunset light show"),
            ("royal", "Royal light show"),
        ]
        print("\nAvailable light colors/modes:")
        for color, desc in colors:
            print(f"  {color:10s} - {desc}")
        return True

    if args.color:
        success = await controller.set_light_color(args.color)
        print(
            f"Light color set to '{args.color}': {'Success' if success else 'Failed'}"
        )
    elif args.pool:
        success = await controller.toggle_pool_lights(on=not args.off)
        print(
            f"Pool lights turned {'on' if not args.off else 'off'}: {'Success' if success else 'Failed'}"
        )
    elif args.spa:
        success = await controller.toggle_spa_lights(on=not args.off)
        print(
            f"Spa lights turned {'on' if not args.off else 'off'}: {'Success' if success else 'Failed'}"
        )
    else:
        success = await controller.toggle_pool_lights(on=not args.off)
        success = await controller.toggle_spa_lights(on=not args.off) and success
        print(
            f"All lights turned {'on' if not args.off else 'off'}: {'Success' if success else 'Failed'}"
        )

    return True


async def handle_heater(args, controller: PoolController):
    """Handle heater control commands."""
    if args.off:
        success = await controller.turn_off_spa_heater()
        print(f"Spa heater turned off: {'Success' if success else 'Failed'}")
    else:
        temperature = args.temperature
        success = await controller.turn_on_spa_heater(temperature=temperature)
        temp_msg = f" to {temperature}°" if temperature else ""
        print(f"Spa heater turned on{temp_msg}: {'Success' if success else 'Failed'}")

    return True


async def handle_temperature(args, controller: PoolController):
    """Handle temperature queries."""
    temps = await controller.get_temperatures()
    unit = "°F"  # Default unit

    print("\nTEMPERATURES")
    print("-" * 30)
    print(f"  Air Temperature:  {temps.get('air', 'N/A'):>5}{unit}")
    print(f"  Pool Temperature: {temps.get('pool', 'N/A'):>5}{unit}")
    print(f"  Spa Temperature:  {temps.get('spa', 'N/A'):>5}{unit}")
    print(f"  Pool Setpoint:    {temps.get('pool_setpoint', 'N/A'):>5}{unit}")
    print(f"  Spa Setpoint:     {temps.get('spa_setpoint', 'N/A'):>5}{unit}")
    print()

    return True


async def handle_features(args, controller: PoolController):
    """Handle feature control commands."""
    circuits = await controller.get_circuits()

    if not circuits:
        print("No circuits found or unable to connect", file=sys.stderr)
        return False

    if args.list:
        print("\nAVAILABLE FEATURES")
        print("-" * 30)
        for name, info in circuits.items():
            status_str = "ON" if info.get("is_on", False) else "off"
            print(f"  {name:20s}: [{status_str:>3}]")
        print()
        return True

    if not args.feature:
        print("Please specify a feature to control", file=sys.stderr)
        return False

    feature = args.feature
    if not args.off:
        success = await controller.turn_on_feature(feature)
        print(f"Feature '{feature}' turned on: {'Success' if success else 'Failed'}")
    else:
        success = await controller.turn_off_feature(feature)
        print(f"Feature '{feature}' turned off: {'Success' if success else 'Failed'}")

    return True


async def handle_status(args, controller: PoolController):
    """Handle status display."""
    status = await controller.get_status()

    if not status:
        print("Unable to get status from controller", file=sys.stderr)
        return False

    print_status_table(status)
    return True


def create_parser():
    """Create argument parser."""
    parser = argparse.ArgumentParser(
        description="Pentair ScreenLogic Pool Controller CLI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  source venv/bin/activate
  python poolctl.py discover
  python poolctl.py --host 10.1.1.172 status
  python poolctl.py --host 10.1.1.172 --port 80 lights --pool --on
  python poolctl.py --host 10.1.1.172 --port 80 lights --color party
  python poolctl.py --host 10.1.1.172 --port 80 heater --on --temperature 102
  python poolctl.py --host 10.1.1.172 --port 80 heater --off
  python poolctl.py --host 10.1.1.172 --port 80 temperature
  python poolctl.py --host 10.1.1.172 --port 80 features --list
  python poolctl.py --host 10.1.1.172 --port 80 features "Waterfall" --on
        """.replace("%", "%%"),  # Escape % for argparse
    )

    parser.add_argument(
        "--host",
        "-H",
        default="localhost",
        help="ScreenLogic controller IP address (default: localhost)",
    )

    parser.add_argument(
        "--port",
        "-p",
        type=int,
        default=1444,
        help="ScreenLogic controller port (default: 1444)",
    )

    subparsers = parser.add_subparsers(dest="command", help="Command to execute")

    # Discover command
    discover_parser = subparsers.add_parser(
        "discover", help="Discover ScreenLogic units on network"
    )

    # Lights command
    lights_parser = subparsers.add_parser("lights", help="Control pool and spa lights")
    lights_group = lights_parser.add_mutually_exclusive_group()
    lights_group.add_argument(
        "--pool", action="store_true", help="Control pool lights only"
    )
    lights_group.add_argument(
        "--spa", action="store_true", help="Control spa lights only"
    )
    lights_group.add_argument(
        "--color",
        metavar="COLOR",
        help="Set light color (blue, green, red, white, purple, party, romance, caribbean, american, sunset, royal)",
    )
    lights_group.add_argument(
        "--discovery", action="store_true", help="Show available light colors/modes"
    )
    lights_parser.add_argument(
        "--on", action="store_true", default=True, help="Turn lights on (default)"
    )
    lights_parser.add_argument("--off", action="store_true", help="Turn lights off")

    # Heater command
    heater_parser = subparsers.add_parser("heater", help="Control spa heater")
    heater_group = heater_parser.add_mutually_exclusive_group()
    heater_group.add_argument(
        "--on", action="store_true", default=True, help="Turn heater on (default)"
    )
    heater_group.add_argument("--off", action="store_true", help="Turn heater off")
    heater_parser.add_argument(
        "--temperature", "-t", type=int, metavar="TEMP", help="Set heater temperature"
    )

    # Temperature command
    temp_parser = subparsers.add_parser("temperature", help="Check temperatures")

    # Features command
    features_parser = subparsers.add_parser(
        "features", help="Control auxiliary features"
    )
    features_parser.add_argument(
        "--list", action="store_true", help="List available features"
    )
    features_parser.add_argument("feature", nargs="?", help="Feature name to control")
    features_group = features_parser.add_mutually_exclusive_group()
    features_group.add_argument(
        "--on", action="store_true", default=True, help="Turn feature on (default)"
    )
    features_group.add_argument("--off", action="store_true", help="Turn feature off")

    # Status command
    status_parser = subparsers.add_parser("status", help="Show status of all equipment")

    return parser


async def main():
    """Main entry point."""
    parser = create_parser()
    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return 1

    # Handle discover command separately (no connection needed)
    if args.command == "discover":
        print("Discovering ScreenLogic units on network...")
        print("(This may take a few seconds...)\n")
        devices = await discover_units()
        if devices:
            print(f"Found {len(devices)} device(s):\n")
            for device in devices:
                print(f"  Name:    {device.get('name', 'Unknown')}")
                print(f"  Address: {device.get('address')}:{device.get('port')}")
                print(
                    f"  Type:    {device.get('type')} / Subtype: {device.get('subtype')}"
                )
                print()
        else:
            print("No devices found")
        return 0

    # Handle light color discovery (no connection needed)
    if args.command == "lights" and getattr(args, "discovery", False):
        colors = [
            ("blue", "Solid blue"),
            ("green", "Solid green"),
            ("red", "Solid red"),
            ("white", "Solid white"),
            ("purple", "Solid purple"),
            ("party", "Party light show"),
            ("romance", "Romance light show"),
            ("caribbean", "Caribbean light show"),
            ("american", "American light show"),
            ("sunset", "Sunset light show"),
            ("royal", "Royal light show"),
        ]
        print("Available light colors/modes:")
        for color, desc in colors:
            print(f"  {color:10s} - {desc}")
        return 0

    # Create controller
    controller = PoolController(args.host, args.port)

    # Connect to controller
    print(f"Connecting to ScreenLogic controller at {args.host}:{args.port}...")
    if not await controller.connect():
        print("Failed to connect to controller", file=sys.stderr)
        return 1

    print("Connected successfully")

    try:
        # Route to appropriate handler
        if args.command == "lights":
            await handle_lights(args, controller)
        elif args.command == "heater":
            await handle_heater(args, controller)
        elif args.command == "temperature":
            await handle_temperature(args, controller)
        elif args.command == "features":
            await handle_features(args, controller)
        elif args.command == "status":
            await handle_status(args, controller)

    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        import traceback

        traceback.print_exc()
        return 1
    finally:
        await controller.disconnect()

    return 0


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
