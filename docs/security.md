# Security boundaries

Use authorized applications, synthetic text and dedicated test accounts. Review the configuration, CSS, corpus, font files, browser executable and application code before running them. The configuration can select local files and output directories. Run the CLI as an unprivileged user in a disposable checkout.

## Browser isolation

Application pages execute JavaScript. Playwright uses a fresh context per width, blocks service workers and filters normal requests by the configured origin. For a local page, the renderer checks the resolved paths relative to the page's parent. Keep all local test assets in a dedicated directory. Host third-party fonts and dependencies on the test origin or expect differences when requests are blocked.

Browser request filtering alone cannot provide network isolation. Redirects, WebSockets and other browser traffic require independent controls. Restrict runner egress and access to private services and credentials. Keep the browser runtime updated. On supported Linux hosts use `AKSHAR_SANDBOX=1` to request Chromium sandboxing and verify the runtime with `akshar doctor`. The default Chromium launch leaves sandboxing disabled. A container alone provides no guarantee that a hostile page is safe.

## Data and snapshots

Reports and snapshots can include full page text, form values, screenshots, selectors, local paths and errors. Test with disposable data. Never point checks at pages containing live passwords, customer data or payment details. Restrict access to CI artifacts and inspect all report formats before public release. The HTML viewer embeds images and runs its bundled script locally. Open only reports from known sources.

Keep approved snapshots, lock files, staging directories and history in a trusted workspace. Verify the originating commit before approval. SHA-256 checksums catch accidental corruption. Anyone able to rewrite both the manifest and checksums can replace the reference. Use branch review or authenticated artifact storage to control that boundary. Avoid shared writable folders and symlinked paths. Apply disk, memory and time limits when running large cases.

## CI and disclosure

Use isolated PR runners with read-only permissions, no deployment secrets and no persisted checkout credentials. Run release publication only from a reviewed revision. Configure dependency and browser updates alongside baseline reviews.

For suspected vulnerabilities, use GitHub private vulnerability reporting if enabled, or contact the maintainers privately. Include the affected version, platform, observed impact and a minimal redacted reproduction. Keep credentials and private reports out of public issues.
