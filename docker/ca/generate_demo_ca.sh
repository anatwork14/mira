#!/usr/bin/env bash
# ==============================================================================
# MIRA Demo-Only CA & Synthetic Target Certificate Generator (Milestone M02)
#
# SECURITY NOTICE:
#   - This CA is strictly for isolated Docker lab testing ONLY.
#   - This script NEVER installs certificates into the host OS trust store.
#   - Private keys stay inside OUT_DIR and should never be committed to git.
# ==============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OUT_DIR="${OUT_DIR:-${SCRIPT_DIR}/out}"
mkdir -p "${OUT_DIR}"

CA_KEY="${OUT_DIR}/mira-demo-ca.key"
CA_CRT="${OUT_DIR}/mira-demo-ca.crt"
TARGET_KEY="${OUT_DIR}/target.local.key"
TARGET_CSR="${OUT_DIR}/target.local.csr"
TARGET_CRT="${OUT_DIR}/target.local.crt"
TARGET_EXT="${OUT_DIR}/target.local.ext"

if ! command -v openssl >/dev/null 2>&1; then
  echo "ERROR: openssl is required to generate demo certificates." >&2
  exit 1
fi

# 1. Generate Demo Root CA (short-lived, lab-only)
openssl req -x509 -newkey rsa:2048 -nodes \
  -keyout "${CA_KEY}" \
  -out "${CA_CRT}" \
  -days 7 \
  -subj "/CN=MIRA-DEMO-ONLY-CA/O=MIRA-LAB"

# 2. Generate Synthetic Target Leaf Certificate signed by Demo CA
cat > "${TARGET_EXT}" <<'EOF'
authorityKeyIdentifier=keyid,issuer
basicConstraints=CA:FALSE
keyUsage = digitalSignature, keyEncipherment
extendedKeyUsage = serverAuth
subjectAltName = DNS:target.local,DNS:api.target.local,DNS:blocked.target.local,DNS:synthetic-target,IP:127.0.0.1
EOF

openssl req -newkey rsa:2048 -nodes \
  -keyout "${TARGET_KEY}" \
  -out "${TARGET_CSR}" \
  -subj "/CN=target.local/O=MIRA-LAB"

openssl x509 -req \
  -in "${TARGET_CSR}" \
  -CA "${CA_CRT}" \
  -CAkey "${CA_KEY}" \
  -CAcreateserial \
  -out "${TARGET_CRT}" \
  -days 7 \
  -extfile "${TARGET_EXT}"

mkdir -p "${OUT_DIR}/mitmproxy"
cat "${CA_KEY}" "${CA_CRT}" > "${OUT_DIR}/mitmproxy/mitmproxy-ca.pem"
cp "${CA_CRT}" "${OUT_DIR}/mitmproxy/mitmproxy-ca-cert.pem"
chmod 600 "${CA_KEY}" "${TARGET_KEY}"
chmod 644 "${CA_CRT}" "${TARGET_CRT}" "${OUT_DIR}/mitmproxy/mitmproxy-ca.pem" "${OUT_DIR}/mitmproxy/mitmproxy-ca-cert.pem"
echo "Generated DEMO-ONLY CA and target certificates in: ${OUT_DIR}"
echo "NOTE: Never install ${CA_CRT} into your host OS trust store."
