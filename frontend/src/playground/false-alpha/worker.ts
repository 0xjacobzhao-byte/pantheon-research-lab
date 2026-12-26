import { examine, outcome, type Setup } from "./lab";

export type Job = { one: Setup } | { many: Setup[] };

self.onmessage = ({ data }: MessageEvent<Job>) => {
  if ("many" in data) {
    for (const setup of data.many) self.postMessage({ setup, outcome: outcome(setup) });
    self.postMessage({ done: true });
    return;
  }
  const steps = examine(data.one);
  for (;;) {
    const { done, value } = steps.next();
    self.postMessage({ part: value, done });
    if (done) return;
  }
};
