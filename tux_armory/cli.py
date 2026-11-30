from __future__ import annotations

import argparse
import dataclasses
import json
import sys
from .utils.config import Settings

from .backend import AuraManager, BatteryManager, FanManager, GpuManager, NvidiaTelemetry, PowerManager, PresetManager
from .backend.base import BackendError


def _status() -> dict[str, object]:
    power, gpu = PowerManager(), GpuManager()
    result: dict[str, object] = {
        "power": {"backend": power.backend_name, "available": power.status().available},
        "gpu": {"backend": gpu.backend_name, "available": gpu.status().available,
                "hybrid_offload": gpu.hybrid_offload_available()},
    }
    battery = BatteryManager()
    result["battery"] = {"available": battery.status().available}
    try:
        result["battery"]["limits"] = battery.get_limits()  # type: ignore[index]
    except BackendError as exc:
        result["battery"]["error"] = str(exc)  # type: ignore[index]
    telemetry = NvidiaTelemetry().read()
    if telemetry:
        result["nvidia"] = dataclasses.asdict(telemetry) if dataclasses.is_dataclass(telemetry) else telemetry.__dict__
    else:
        result["nvidia"] = {"available": False}
    result["fans"] = [dataclasses.asdict(fan) if dataclasses.is_dataclass(fan) else fan.__dict__ for fan in FanManager().get_fans()]
    for label, manager, getter in (("power", power, "get_profile"), ("gpu", gpu, "get_mode")):
        try:
            result[label]["current"] = getattr(manager, getter)()  # type: ignore[index]
        except BackendError as exc:
            result[label]["error"] = str(exc)  # type: ignore[index]
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tux-armory", description="Linux power and GPU controls")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("status", help="Show detected backends and current state")
    commands.add_parser("profiles", help="List available power profiles")
    commands.add_parser("gpu", help="List GPU modes")
    set_profile = commands.add_parser("set-profile", help="Change the power profile")
    set_profile.add_argument("profile")
    set_gpu = commands.add_parser("set-gpu", help="Request a GPU mode change")
    set_gpu.add_argument("mode")
    def _validate_charge_limit_arg(val: str) -> int:
        try:
            return BatteryManager.validate_limit(val)
        except BackendError as exc:
            raise argparse.ArgumentTypeError(str(exc))

    battery = commands.add_parser("set-charge-limit", help="Set battery charge limit percentage (20 to 100)")
    battery.add_argument("percent", type=_validate_charge_limit_arg, help="Target percentage between 20 and 100 (e.g. 80 or 80%%)")
    presets = commands.add_parser("presets", help="List or apply combined presets")
    preset_actions = presets.add_subparsers(dest="preset_action", required=True)
    preset_actions.add_parser("list", help="List presets")
    apply_preset = preset_actions.add_parser("apply", help="Apply a preset")
    apply_preset.add_argument("name")
    aura = commands.add_parser("aura", help="Control keyboard Aura lighting")
    aura.add_argument("action", choices=["mode", "brightness", "color"])
    aura.add_argument("values", nargs="+")
    settings = commands.add_parser("settings", help="Show or update application settings")
    settings.add_argument("--minimize-to-tray", action=argparse.BooleanOptionalAction, default=None)
    settings.add_argument("--start-minimized", action=argparse.BooleanOptionalAction, default=None)
    settings.add_argument("--poll-interval", type=int)
    launch_cmd = commands.add_parser("launch-dgpu", help="Run a command or application on the dedicated GPU via PRIME offload")
    launch_cmd.add_argument("cmd", nargs=argparse.REMAINDER, help="Command and arguments to execute")
    apps_cmd = commands.add_parser("list-apps", help="List discoverable desktop applications")
    apps_cmd.add_argument("--search", "-s", default="", help="Filter applications by name or command")
    args = parser.parse_args(argv)
    try:
        if args.command == "status":
            print(json.dumps(_status(), indent=2))
        elif args.command == "profiles":
            print("\n".join(PowerManager().get_profiles()))
        elif args.command == "gpu":
            manager = GpuManager()
            print("\n".join(manager.get_modes()))
            print(f"Hybrid PRIME offload: {'available' if manager.hybrid_offload_available() else 'not detected'}")
        elif args.command == "set-profile":
            PowerManager().set_profile(args.profile)
        elif args.command == "set-gpu":
            GpuManager().set_mode(args.mode)
        elif args.command == "set-charge-limit":
            BatteryManager().set_limit(args.percent)
            print(f"Battery charge limit set to {args.percent}%")
        elif args.command == "presets":
            manager = PresetManager(power=PowerManager(), gpu=GpuManager(), battery=BatteryManager(), aura=AuraManager())
            if args.preset_action == "list":
                print("\n".join(manager.list()))
            else:
                manager.apply(args.name)
        elif args.command == "aura":
            manager = AuraManager()
            if args.action == "mode" and len(args.values) == 1: manager.set_mode(args.values[0])
            elif args.action == "brightness" and len(args.values) == 1: manager.set_brightness(int(args.values[0]))
            elif args.action == "color" and len(args.values) == 3: manager.set_color(*(int(v) for v in args.values))
            else: raise BackendError("Use: aura mode MODE | brightness 0-3 | color RED GREEN BLUE")
        elif args.command == "settings":
            preferences = Settings()
            changes = {key: value for key, value in {
                "minimize_to_tray": args.minimize_to_tray,
                "start_minimized": args.start_minimized,
                "poll_interval": args.poll_interval,
            }.items() if value is not None}
            if changes:
                preferences.update(**changes)
            print(json.dumps({
                "minimize_to_tray": preferences.minimize_to_tray,
                "start_minimized": preferences.start_minimized,
                "poll_interval": preferences.poll_interval,
            }, indent=2))
        elif args.command == "launch-dgpu":
            if not args.cmd:
                raise BackendError("A command is required. Usage: tux-armory launch-dgpu <command> [args...]")
            from .ui.launch import launch_on_dgpu
            proc = launch_on_dgpu(args.cmd)
            print(f"Launched on dGPU (PID {proc.pid}): {' '.join(args.cmd)}")
        elif args.command == "list-apps":
            from .ui.launch import discover_applications
            apps = discover_applications()
            q = args.search.lower().strip()
            filtered = [a for a in apps if not q or q in a.name.lower() or q in a.exec_cmd.lower()]
            for a in filtered:
                print(f"{a.name} -> {a.exec_cmd}")
    except BackendError as exc:
        print(f"tux-armory: {exc}", file=sys.stderr)
        return 1
    return 0
