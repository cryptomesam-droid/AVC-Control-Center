# GitHub handoff — AVC-Control-Center

This release is prepared for the private repository named `AVC-Control-Center`.

## Recommended upload

1. Open the private GitHub repository.
2. Use **Add file → Upload files**.
3. Upload the contents of this project folder (not the outer ZIP itself).
4. Commit to `main` with message: `Consolidate AVC production-readiness work`.
5. Confirm the `.github/workflows/tests.yml` workflow starts and passes.

For a large folder tree, the most reliable method is Git from a computer:

```bash
git clone <your-private-repository-url>
# Copy the contents of this release folder into the cloned repository.
git add .
git status --short
# Review carefully: no .env, database dumps, private keys, or proxy credentials.
git commit -m "Consolidate AVC production-readiness work"
git push origin main
```

Never paste a GitHub personal access token into ChatGPT or commit it to the repository.
The repository push has not been performed by this build environment; it requires an
authenticated GitHub session on the user's device.
