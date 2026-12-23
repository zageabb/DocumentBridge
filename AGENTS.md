# DocumentBridge agent instructions

Goal: a reusable local Python document library (profile P5). Read README.md, DEVELOPMENT.md, DID.md, STANDARD_VERSION.md and the relevant manual and tests before a change.

- Keep format-specific code in adapters. Keep the core independent of UI, storage and deployment.
- Check the shared capability registry and licence evidence before you add dependencies or reuse source. Do not copy private code or documents into this public repository.
- Use synthetic test files. Do not add credentials, live data or private configuration. Do not access enterprise services.
- Preserve original files. Do not execute macros or scripts in documents. Keep network access disabled in CI.
- Use temporary directories for test outputs. Do not write to the CI checkout.
- Run static checks and the approved ForgeBridge test command. Record actual results. Update the user manual for each visible change. Use ASD-STE100 Issue 9 principles for technical text.
- Work on a feature branch. Record branch ownership in DEVELOPMENT.md. Do not change other applications or CI operator configuration.
- A release needs exact-head CI and separate independent acceptance. Do not merge or deploy without owner approval.
- UI and reverse proxy rules are not applicable to this library. If a future web service needs a proxy adaptation, use LOCAL_UBUNTU_PROXY_COMPAT and test root and prefix routes.
- Report changed files, test evidence, remaining risks and approval gates.
