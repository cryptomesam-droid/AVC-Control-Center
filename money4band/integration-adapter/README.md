# Money4Band adapter
`apps.json` is the app catalog the backend uses to generate per-node compose files
(`GET /api/nodes/{id}/compose`). Add an app here and it appears in the generator.
Verify each image and flag against Money4Band's own config before deploying; providers change them.
Run the generated stacks on your VPS/home machines; the Render service only manages and monitors.
