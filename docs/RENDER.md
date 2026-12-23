# Deploy on Render
From the screenshot's "Create a new Service" screen, select **New Web Service** under Web Services. Do not choose Static Site or Private Service: Base44 requires a reachable HTTPS API.

## Repository first
Render builds Docker images from a Git repository. Extract this ZIP locally, create a new private GitHub repository (e.g. molecular-brain-api), and upload the folder contents, including Dockerfile, app/, tests/, docs/, requirements.txt, data/ and render.yaml. The Dockerfile should be at the repo root. Never commit a real .env file or secret. Alternatively use Git:

```sh
git init
git add .
git commit -m "Add scientific research backend"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/YOUR_REPO.git
git push -u origin main
```

## Configure web service
1. Connect your repository and select main.
2. Name: molecular-brain-api (or your preferred name).
3. Language/runtime: Docker.
4. Root directory: blank if the Dockerfile is at the root.
5. Leave build and start overrides blank. Dockerfile provides the command and binds to 0.0.0.0 using Render's PORT.
6. Choose a service plan. Full docking and atlas processing can exceed small instance capacity; monitor RAM and CPU and choose a paid instance only if the costs are acceptable. The optional render.yaml selects a paid Starter plan; review before using it. Do not assume that the smallest plan will work for all computations.
7. Environment variables: API_KEY = a newly generated strong secret (minimum 24 characters), DATA_DIR = /srv/data.
8. Health check path: /health. Deploy and inspect build logs.
9. Copy the actual HTTPS onrender.com service URL from your dashboard.
10. Visit URL/health and URL/docs. Run authenticated /capabilities and /analyze using the examples in README, replacing the local base URL.
11. Add your URL and API key to Base44's server-side secrets (see BASE44.md).

For the atlas, build/download data separately and include it in the Docker build only if redistribution is permitted; or configure Render persistent disk and populate it using a controlled admin workflow. A normal container filesystem is ephemeral; do not rely on runtime writes surviving redeploys.

If builds fail: check wheel availability for Python 3.11/Linux x86-64 and package versions in requirements.txt. Review logs for missing dependencies. If OOM occurs, reduce concurrency (already one docking worker), select a larger instance, and avoid large atlas requests. No execution on Base44 can substitute for a functioning deployment.

Official docs:
- https://render.com/docs/docker
- https://render.com/docs/web-services
- https://render.com/docs/health-checks
- https://render.com/docs/blueprint-spec

The ZIP is source code, not an already deployed Render service.
