# Native Performance Comparison (D24)

| Configuration | Installer / Image Size | Host Containers | Status |
| --- | --- | --- | --- |
| B0: Docker Baseline (`beta.3`) | `~1.15 GB` images + models | `6` containers | Qualified (`43/43`) |
| B2: Docker-Free Native Lite (`MIRA.app` + DMG) | `13M` DMG / `35M` `.app` | `0` containers | Qualified (`LOCAL_DEVELOPMENT_PACKAGE_ONLY`) |
| Native `browser.rules.get` UDS IPC (`n=15`) | `—` | `0` containers | `p50=0.15 ms`, `p95=0.44 ms` |
