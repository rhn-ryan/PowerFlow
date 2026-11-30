# TuxArmory Architecture & Extension Guide

TuxArmory is built around decoupled backend abstractions. Hardware interactions are isolated into independent driver classes that interface directly with Linux kernel sysfs nodes, D-Bus interfaces, or system command utilities.

## Core Architecture

```
┌────────────────────────────────────────────────────────┐
│                      TuxArmory                         │
│         PySide6 Desktop GUI  /  CLI Interface          │
└──────────────────────────┬─────────────────────────────┘
                           │
             ┌─────────────┼─────────────┐
             ▼             ▼             ▼
       PowerManager    GpuManager   BatteryManager
             │             │             │
    ┌────────┴────────┐    │             ├─ sysfs (Standard Linux)
    │ platform_profile│    │             ├─ ideapad (Lenovo Conservation)
    │ powerprofilesctl│    │             ├─ thinkpad (Legacy stop/start)
    └─────────────────┘    │             └─ asusctl (ASUS fallback)
                           │
                  ┌────────┴────────┐
                  │ supergfxctl     │
                  │ envycontrol     │
                  │ system76-power  │
                  │ prime-offload   │
                  └─────────────────┘
```

## Backend Modules

### 1. Power Profiles (`tux_armory/backend/power.py`)
- **`PlatformProfileDriver`**: Standard ACPI platform profile `/sys/firmware/acpi/platform_profile` (supported by ASUS, Lenovo ThinkPad/IdeaPad, Dell, HP, Framework).
- **`PowerProfilesDaemonDriver`**: D-Bus daemon backend accessible via `powerprofilesctl` on standard desktop installations.

### 2. GPU Switching & Acceleration (`tux_armory/backend/gpu.py`)
- **`SupergfxctlDriver`**: Communicates with the `supergfxd` D-Bus daemon.
- **`EnvycontrolDriver`**: Cross-distro GPU switcher for NVIDIA Optimus laptops.
- **`System76PowerGpuDriver`**: Graphics switcher for System76 / Pop!_OS systems.
- **PRIME Offload**: Execution of individual applications on dedicated GPUs via `__NV_PRIME_RENDER_OFFLOAD=1 __GLX_VENDOR_LIBRARY_NAME=nvidia`.

### 3. Battery Health & Charging Limits (`tux_armory/backend/battery.py`)
- **Standard Linux sysfs**: Reads and writes to `/sys/class/power_supply/BAT*/charge_control_end_threshold`.
- **Lenovo IdeaPad**: Interfaces with `conservation_mode` across `ideapad_acpi` and `ideapad_laptop` platform drivers.
- **ThinkPad Legacy**: Supports `/sys/class/power_supply/BAT*/charge_stop_threshold`.
- **ASUS fallback**: Uses `asusctl battery limit`.

### 4. Keyboard Lighting & LEDs (`tux_armory/backend/aura.py`)
- **ASUS Aura D-Bus & CLI**: Hardware-tailored effect maps for single-zone and multi-zone ASUS gaming laptops.
- **OpenRGB**: Universal multi-vendor RGB peripheral control.
- **Generic Linux LED class**: Standard `/sys/class/leds/*kbd_backlight/brightness` brightness control for any backlit keyboard.

### 5. PolicyKit Root Helper (`data/tux-armory-sysfs-helper`)
- Privileged sysfs writes (platform profile, battery thresholds, conservation mode) are narrowly validated and executed via `pkexec` without running entire applications as root.
