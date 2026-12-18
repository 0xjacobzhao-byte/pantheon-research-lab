# Pantheon Research Lab workspace

Start the [local API](../backend/README.md) on port 8100. From the repository root use Node.js 20 and npm.

```sh
cd frontend
npm ci
npm test
npm run build
VITE_PROXY_TARGET=http://127.0.0.1:8100 npm run dev -- --host 127.0.0.1
```

Open [the workspace](http://127.0.0.1:5173). Expand the evidence hash and quotation, then switch from Model B to Model C. **Five models** opens the cached comparison. **Examples** includes equity samples, macro risk, research operations, lineage, paper simulations and BTC.

The development server proxies `/api` to `VITE_PROXY_TARGET`. Its default is `http://localhost:8000` for compatibility. Compose supplies the container target. To use your own responses locally, see the [Python workflow](../docs/verification.md).
