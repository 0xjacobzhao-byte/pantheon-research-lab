import { install } from "./python";

const scope = self as unknown as {
  postMessage(message: unknown): void;
  onmessage: ((event: MessageEvent) => void) | null;
} & Record<string, unknown>;

let check: ReturnType<typeof install> | undefined;

/** Pyodide waits forever when a file cannot be fetched, so report that here. */
function watchDownloads() {
  const real = self.fetch.bind(self);
  self.fetch = async (...request) => {
    try {
      const response = await real(...request);
      if (!response.ok) throw new Error(`Download failed (${response.status}).`);
      return response;
    } catch (error) {
      scope.postMessage({ type: "error", message: String(error) });
      throw error;
    }
  };
}

/** After loading, nothing here needs the network, so remove the usual ways to reach it. */
function closeNetwork() {
  const refuse = () => {
    throw new Error("The checker has no network access.");
  };
  for (const name of ["fetch", "XMLHttpRequest", "WebSocket", "EventSource", "WebTransport", "Worker", "caches", "importScripts"]) {
    Object.defineProperty(self, name, { value: refuse, configurable: false, writable: false });
  }
}

scope.onmessage = async ({ data }) => {
  try {
    if (data.type === "load") {
      watchDownloads();
      const { loadPyodide } = await import(/* @vite-ignore */ `${data.runtime}pyodide.mjs`);
      check = install(await loadPyodide({ indexURL: data.runtime }));
      closeNetwork();
      scope.postMessage({ type: "ready" });
    } else if (check) {
      const { source, report, company } = data.inputs;
      const result = JSON.parse(check(source, report, company));
      scope.postMessage({ type: "result", id: data.id, result });
    }
  } catch (error) {
    scope.postMessage({ type: "error", id: data.id, message: String(error).trim().split("\n").pop() });
  }
};
