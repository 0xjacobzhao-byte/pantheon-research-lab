import type { Detail, Outcome, Setup } from "./lab";
import type { Job } from "./worker";

const QUIET_LIMIT = 60_000;

interface Handlers<T> {
  onData(message: T): void;
  onDone(): void;
  onFail(): void;
}

/** Starts a job in a worker of its own. Calling the result ends it, so no late answer can arrive. */
function start<T extends { done?: boolean }>(job: Job, { onData, onDone, onFail }: Handlers<T>) {
  let worker: Worker | undefined;
  let timer: ReturnType<typeof setTimeout>;
  const stop = () => {
    clearTimeout(timer);
    worker?.terminate();
    worker = undefined;
  };
  const fail = () => {
    if (!worker) return;
    stop();
    onFail();
  };
  const wait = () => {
    clearTimeout(timer);
    timer = setTimeout(fail, QUIET_LIMIT);
  };
  try {
    worker = new Worker(new URL("./worker.ts", import.meta.url), { type: "module" });
  } catch {
    timer = setTimeout(onFail);
    return stop;
  }
  worker.onerror = fail;
  worker.onmessage = ({ data }: MessageEvent<T>) => {
    if (!worker) return;
    wait();
    onData(data);
    if (data.done) {
      stop();
      onDone();
    }
  };
  worker.postMessage(job);
  wait();
  return stop;
}

export function runOne(setup: Setup, onPart: (part: Partial<Detail>, done: boolean) => void, onFail: () => void) {
  return start<{ part: Partial<Detail>; done: boolean }>(
    { one: setup },
    { onData: ({ part, done }) => onPart(part, done), onDone: () => {}, onFail },
  );
}

/** Shares the setups between up to four workers. */
export function runMany(setups: Setup[], onRow: (setup: Setup, outcome: Outcome) => void, onDone: () => void, onFail: () => void) {
  const count = Math.max(1, Math.min(4, (navigator.hardwareConcurrency || 2) - 1, setups.length));
  let left = count;
  const stops = Array.from({ length: count }, (_, i) =>
    start<{ setup?: Setup; outcome?: Outcome; done?: boolean }>(
      { many: setups.filter((_, at) => at % count === i) },
      {
        onData: (row) => row.setup && row.outcome && onRow(row.setup, row.outcome),
        onDone: () => --left === 0 && onDone(),
        onFail: () => {
          stop();
          onFail();
        },
      },
    ),
  );
  const stop = () => stops.forEach((end) => end());
  return stop;
}
