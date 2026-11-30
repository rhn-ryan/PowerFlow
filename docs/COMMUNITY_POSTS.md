# TuxArmory Community Announcement Templates

Use these pre-formatted posts when sharing TuxArmory on forums and communities.

## Reddit Post (r/linux, r/linux_gaming, r/ASUSROG)

**Title:**
TuxArmory: A lightweight, multi-vendor Linux hardware, power profile, and dGPU control center

**Body:**
Hey everyone! I built **TuxArmory**, a native PySide6 and CLI utility designed to give Linux gaming laptops and workstations unified power and hardware management.

### Key Features
- **Power Profiles:** Seamless switching between Quiet, Balanced, and Performance via ACPI `platform_profile` and native daemons (`asusctl`).
- **Dedicated GPU Launcher & Switching:** Integrated application search, flatpak/desktop discovery, custom file picker, and one-click execution via NVIDIA PRIME offload (`__NV_PRIME_RENDER_OFFLOAD=1`).
- **Battery Health Preservation:** Configurable charge thresholds (60%, 80%, custom % from 20% to 100%) to preserve battery longevity.
- **Keyboard Lighting:** Keyboard Aura RGB lighting and brightness controls.
- **Live Hardware Telemetry:** CPU governors, temperatures, fan speeds, and NVIDIA VRAM/power metrics.
- **Multi-Vendor Architecture:** Modular backend drivers supporting ASUS, Lenovo IdeaPad/ThinkPad, Dell, HP, Framework, and System76.

- GitHub: https://github.com/rhn-ryan/TuxArmory
- Releases & Downloads: https://github.com/rhn-ryan/TuxArmory/releases/tag/v0.2.0

Feedback and contributions are warmly welcome!

---

## Hacker News (Show HN)

**Title:**
Show HN: TuxArmory – Open-source Linux power, GPU switching, and hardware controls

**URL / Text:**
https://github.com/rhn-ryan/TuxArmory

TuxArmory is a lightweight, cross-distro Linux hardware and performance control center designed for gaming laptops. It abstracts vendor-specific ACPI sysfs interfaces, D-Bus daemons, and NVIDIA PRIME render offload into a clean PySide6 interface and scriptable CLI.
