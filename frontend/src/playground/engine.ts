import type { Inputs, Result } from "./types";

export type EngineState = "waiting" | "loading" | "ready" | "failed";

const CHECK_LIMIT = 20_000;
const LOAD_LIMIT = 120_000;

/** Runs the Python checker in a worker, so that a slow text never freezes the page. */
export class Engine {
  private worker?: Worker;
  private ready?: Promise<void>;
  private fail?: (error: Error) => void;
  private jobs = new Map<number, { resolve(r: Result): void; reject(e: Error): void }>();
  private next = 1;

  constructor(
    private runtime: string,
    private onState: (state: EngineState) => void,
  ) {}

  load(): Promise<void> {
    this.ready ??= new Promise((resolve, reject) => {
      this.onState("loading");
      const timer = setTimeout(() => this.fail?.(new Error("Loading took too long.")), LOAD_LIMIT);
      this.fail = (error) => {
        clearTimeout(timer);
        this.stop();
        this.onState("failed");
        reject(error);
      };
      try {
        this.worker = new Worker(new URL("./worker.ts", import.meta.url), { type: "module" });
      } catch (error) {
        this.fail(error as Error);
        return;
      }
      this.worker.onerror = () => this.fail?.(new Error("The checker could not start."));
      this.worker.onmessage = ({ data }) => {
        if (data.type === "ready") {
          clearTimeout(timer);
          this.onState("ready");
          resolve();
        } else if (data.type === "result") {
          this.jobs.get(data.id)?.resolve(data.result);
          this.jobs.delete(data.id);
        } else if (data.id) {
          this.jobs.get(data.id)?.reject(new Error(data.message));
          this.jobs.delete(data.id);
        } else {
          this.fail?.(new Error(data.message));
        }
      };
      this.worker.postMessage({ type: "load", runtime: this.runtime });
    });
    return this.ready;
  }

  async check(inputs: Inputs): Promise<Result> {
    if (this.jobs.size) {
      // A newer check replaces an older one. Give a quick one time to finish.
      await new Promise((done) => setTimeout(done, 500));
      if (this.jobs.size) this.stop();
    }
    await this.load();
    const id = this.next++;
    return new Promise<Result>((resolve, reject) => {
      const timer = setTimeout(() => {
        this.jobs.delete(id);
        this.stop();
        this.onState("waiting");
        reject(new Error("This took longer than 20 seconds and was stopped. Try a shorter text."));
      }, CHECK_LIMIT);
      const done = <T,>(then: (value: T) => void) => (value: T) => {
        clearTimeout(timer);
        then(value);
      };
      this.jobs.set(id, { resolve: done(resolve), reject: done(reject) });
      this.worker?.postMessage({ type: "check", id, inputs });
    });
  }

  /** Ends the worker. The next check starts a new one. */
  stop() {
    this.worker?.terminate();
    this.worker = undefined;
    this.ready = undefined;
    for (const job of this.jobs.values()) job.reject(new Error("The check was stopped."));
    this.jobs.clear();
  }
}
