#!/bin/bash

echo "===================================="
echo "       WEB VAPT HEALTH CHECK"
echo "===================================="

missing=0

for tool in git jq noir opengrep trivy gitleaks rg cosign docker colima
do
    if command -v "$tool" >/dev/null 2>&1; then
        echo "[PASS] $tool is installed"
    else
        echo "[FAIL] $tool is missing"
        missing=$((missing + 1))
    fi
done

echo ""
echo "=== Security Tool Versions ==="

noir --version
opengrep --version
trivy --version | head -n 1
gitleaks version

echo ""
echo "=== GUI Applications ==="

for app in "Burp Suite" "Caido" "ZAP" "Firefox" "Threat-Dragon-ng"
do
    if [ -d "/Applications/$app.app" ]; then
        echo "[PASS] $app is installed"
    else
        echo "[FAIL] $app is missing"
        missing=$((missing + 1))
    fi
done

echo ""
echo "===================================="

if [ "$missing" -eq 0 ]; then
    echo "Health check completed successfully."
    exit 0
else
    echo "$missing required tools are missing."
    exit 1
fi
