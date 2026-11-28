# Native Distribution Audit (D18, D26)

- **Code Signing (`codesign`):** Ad-hoc signature (`codesign --force --deep --sign -`), `codesign --verify --deep --strict` passed. **0 Apple Developer ID identities found**; **not notarized** (`LOCAL_DEVELOPMENT_PACKAGE_ONLY`).
- **Frontend Audit (`npm audit --omit=dev --audit-level=moderate`):** `0` vulnerabilities (`echarts@6.1.0`).
- **Extension Audit (`npm audit`):** `0` vulnerabilities.
- **Public Independence & License:** MIT `LICENSE` bundled in `MIRA.app/Contents/Resources/LICENSE` and DMG root; zero MoMo data or private credentials.
