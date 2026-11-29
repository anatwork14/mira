# Native Proxy Docker-Free Qualification (D04)

**Status:** **NOT QUALIFIED FOR DOCKER-FREE EXECUTION**
- `mitmdump` is not installed natively on the macOS build host or bundled inside `MIRA.app`.
- Proxy mediation remains qualified (`43/43`) via the Docker reference `mira-proxy` container (`mitmproxy 12.3.1`).
- Per D04 rules, native Docker-free HTTP/HTTPS proxy mediation is marked unsupported until a native `mitmdump` sidecar is bundled.
