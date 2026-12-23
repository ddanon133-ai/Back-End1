# Base44 connection instructions
Copy this prompt into your existing Base44 application after deploying and smoke-testing the backend.

---
Connect my existing hybrid molecule research application to my external molecular FastAPI backend. Do not replace existing features or fabricate scientific results. Create server-side secrets MOLECULAR_API_URL (the actual HTTPS Render service URL, no trailing slash) and MOLECULAR_API_KEY (the API_KEY configured in Render). Never put the key into browser code or public logs. Use server-side authenticated functions and enforce per-user access and rate limits. Call the external URL using X-API-Key and JSON content type.

Implement backend calls based on the live /openapi.json contract:
- GET /health and /capabilities for connection and data status.
- POST /analyze with {"smiles": userInput} for properties, SVG and 3D MolBlock. Render SVG safely as an image; use 3Dmol.js for MolBlock.
- POST /molecular-docking only for configured targets, then poll GET /analysis-status/{job_id} at reasonable intervals while queued/running. Stop polling on terminal outcomes. Enforce job ownership in Base44.
- GET /brain-atlas for region IDs/metadata, GET /brain-atlas/mesh/{region} for registered geometry, GET /receptor-distribution?target=... for curated overlay data. Render indexed geometry in Three.js with correct coordinate orientation and units; unknown values stay gray.
- GET /lookup/{source}?identifier=... for database metadata, separate from local molecule calculations.
- POST /simulate-pharmacokinetics only with explicitly entered research assumptions; do not generate defaults from the molecule. Label charts normalized assumption-based scenarios.

Respect evidence and limitations fields; unavailable must remain unavailable, and no artificial numerical results are permitted. Display individual stage failures without losing successful stages. Show network timeout and HTTP error information to administrators; never reveal secrets. Show users a retry option. Preserve clinical uncertainty and research-only notice. Never label a receptor distribution overlay as actual drug distribution, occupancy, inhibition, activation or proven efficacy.

Use the backend's actual response keys rather than hardcoding sample values. Require an administrator to test /health, /capabilities and a valid molecule before declaring the integration complete.
---

Server-side JavaScript fetch pattern (adapt to your Base44 function environment):
```js
const base = Deno.env.get("MOLECULAR_API_URL");
const key = Deno.env.get("MOLECULAR_API_KEY");
if (!base || !key) throw new Error("Molecular backend not configured");
const response = await fetch(base.replace(/\/$/, "") + "/analyze", {
  method: "POST",
  headers: {"Content-Type": "application/json", "X-API-Key": key},
  body: JSON.stringify({smiles: "CCO"}),
  signal: AbortSignal.timeout(30000)
});
const result = await response.json();
if (!response.ok) {
  // Convert to a sanitized, user-appropriate structured error.
  throw new Error("Scientific backend returned HTTP " + response.status);
}
return result;
```
This is an integration example, not a deployed Base44 function; adapt secrets and authenticated server-function APIs to your project. Never send the secret from frontend fetch.
