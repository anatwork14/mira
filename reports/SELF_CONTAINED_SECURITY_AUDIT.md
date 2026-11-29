# Self-Contained Security & Dependency Audit (ND15 / ND16)

## 1. Dynamic Library & Path Isolation Audit
- Scanned all `107` executables, `.dylib`, and `.so` files inside `dist/native-full/MIRA.app` using `otool -L`.
- Result: `EXTERNAL_DYLIB_DEPS: 0` (zero references to `/opt/homebrew`, `/usr/local`, or `/Users/`).
- `llama-server` links exclusively against Apple system frameworks (`Accelerate`, `Foundation`, `Metal`, `MetalKit`, `CoreFoundation`) and `/usr/lib/{libSystem.B,libc++.1,libobjc.A}.dylib`.

## 2. Signing & Notarization Status
- `security find-identity -v -p codesigning`: `0` Developer ID identities on host.
- `codesign --verify --deep --strict dist/native-full/MIRA.app`: **PASS** (`Signature=adhoc`, `Sealed Resources version=2 rules=13 files=1114`).
- **Distribution Signing Verdict:** `LOCAL_AD_HOC_SIGNED_ONLY` (not Apple Developer ID signed or notarized).

## 3. Clean-Room & Leak Checks
- Docker containers running during ND14 acceptance: `0`
- Execution `PATH` during ND14 acceptance: `/usr/bin:/bin` (no Homebrew, Node.js, Rust, or host Python)
- Personal/unrelated data leak scan (`grep -ri "momo"` on bundled `dist/` and `extension/`): `0` matches.
- Native Proxy pre-upstream blocking: `AKIA1234567890ABCDEF` blocked with HTTP `403` before reaching upstream (`native_proxy_blocked_hits = 0`).
