#!/usr/bin/env bash

set -euo pipefail

OS="$(uname -s)"
PROFILE=""
CLI_ONLY=false
FAILED=0

while [[ $# -gt 0 ]]; do
    case "$1" in
        --profile)
            if [[ $# -lt 2 ]]; then
                echo "[ERROR] Missing profile."
                exit 2
            fi
            PROFILE="$2"
            shift 2
            ;;
        --cli-only)
            CLI_ONLY=true
            shift
            ;;
        --help)
            echo "Usage: $0 [--profile macos|kali|ci] [--cli-only]"
            exit 0
            ;;
        *)
            echo "[ERROR] Unknown argument: $1"
            exit 2
            ;;
    esac
done

if [[ -z "$PROFILE" ]]; then
    case "$OS" in
        Darwin) PROFILE="macos" ;;
        Linux) PROFILE="kali" ;;
        *)
            echo "[ERROR] Unsupported operating system."
            exit 2
            ;;
    esac
fi

case "$PROFILE" in
    macos)
        if [[ "$OS" != "Darwin" ]]; then
            echo "[ERROR] macOS profile requires Darwin."
            exit 2
        fi

        REQUIRED=(
            git python3 jq noir opengrep trivy gitleaks
            rg cosign docker colima node npm
            php composer shellcheck shfmt
        )
        ;;

    kali)
        if [[ "$OS" != "Linux" ]]; then
            echo "[ERROR] Kali profile requires Linux."
            exit 2
        fi

        REQUIRED=(git python3 jq rg curl bash)
        CLI_ONLY=true
        ;;

    ci)
        REQUIRED=(git python3 jq bash shellcheck)
        CLI_ONLY=true
        ;;

    *)
        echo "[ERROR] Unsupported profile: $PROFILE"
        exit 2
        ;;
esac

echo "===================================="
echo "       WEB VAPT HEALTH CHECK"
echo "===================================="
echo "[INFO] Operating system: $OS"
echo "[INFO] Architecture: $(uname -m)"
echo "[INFO] Environment profile: $PROFILE"

for tool in "${REQUIRED[@]}"; do
    if command -v "$tool" >/dev/null 2>&1; then
        echo "[PASS] $tool installed."
    else
        echo "[FAIL] $tool missing."
        FAILED=$((FAILED + 1))
    fi
done

if [[ "$PROFILE" == "macos" ]]; then
    echo ""
    echo "=== Scanner Execution Checks ==="

    check_version() {
        local name="$1"
        shift

        if command -v "$name" >/dev/null 2>&1; then
            if "$@" >/dev/null 2>&1; then
                echo "[PASS] $name executes successfully."
            else
                echo "[FAIL] $name execution failed."
                FAILED=$((FAILED + 1))
            fi
        fi
    }

    check_version noir noir --version
    check_version opengrep opengrep --version
    check_version trivy trivy --version
    check_version gitleaks gitleaks version
fi

if [[ "$PROFILE" == "macos" && "$CLI_ONLY" == false ]]; then
    echo ""
    echo "=== GUI Applications ==="

    for app in \
        "Burp Suite" \
        "Caido" \
        "ZAP" \
        "Firefox" \
        "Threat-Dragon-ng"
    do
        if [[ -d "/Applications/$app.app" ||
              -d "$HOME/Applications/$app.app" ]]; then
            echo "[PASS] $app installed."
        else
            echo "[FAIL] $app missing."
            FAILED=$((FAILED + 1))
        fi
    done
fi

echo ""
echo "Failed checks: $FAILED"

if [[ "$FAILED" -gt 0 ]]; then
    echo "[FAIL] Environment validation failed."
    exit 1
fi

echo "[PASS] $PROFILE environment validation completed."
