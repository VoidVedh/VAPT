"""Platform-specific VAPT toolchain profiles."""

import platform
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

MACOS_TOOLS = {
    "git": ["git", "--version"],
    "python3": ["python3", "--version"],
    "jq": ["jq", "--version"],
    "noir": ["noir", "--version"],
    "opengrep": ["opengrep", "--version"],
    "trivy": ["trivy", "--version"],
    "gitleaks": ["gitleaks", "version"],
    "docker": ["docker", "--version"],
    "colima": ["colima", "version"],
    "node": ["node", "--version"],
    "npm": ["npm", "--version"],
    "php": ["php", "--version"],
    "composer": ["composer", "--version"],
    "shellcheck": ["shellcheck", "--version"],
    "shfmt": ["shfmt", "--version"],
}

LINUX_SOURCE_TOOLS = {
    name: MACOS_TOOLS[name]
    for name in (
        "git",
        "python3",
        "jq",
        "noir",
        "opengrep",
        "trivy",
        "gitleaks",
        "shellcheck",
        "shfmt",
    )
}


def select_profile():
    system = platform.system()
    machine = platform.machine()

    if system == "Darwin" and machine == "arm64":
        return (
            "macos-arm64",
            MACOS_TOOLS,
            ROOT / "05-config" / "toolchain-baseline.json",
        )

    if system == "Linux" and machine in ("aarch64", "arm64"):
        return (
            "linux-arm64-source",
            LINUX_SOURCE_TOOLS,
            ROOT / "engagements" / "framework-audit"
            / "toolchain-linux-arm64-source.json",
        )

    raise SystemExit(
        f"[ERROR] Unsupported platform: {system}/{machine}"
    )


if __name__ == "__main__":
    profile, tools, baseline = select_profile()

    print(f"Profile: {profile}")
    print(f"Required tools: {len(tools)}")
    print(f"Baseline: {baseline}")
