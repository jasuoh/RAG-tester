import { mkdirSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { defineConfig } from "@playwright/test";

const server = (port: number, options: string) => ({
  command: `uv run python ../scripts/dev_server.py --port ${port} ${options}`,
  cwd: "../backend",
  url: `http://localhost:${port}/api/project`,
  timeout: 60_000,
  gracefulShutdown: { signal: "SIGINT" as const, timeout: 5000 },
});

const workerPid = join(tmpdir(), "rag-tester-e2e-worker.pid");
process.env.WORKER_PID = workerPid;
const nothing = join(tmpdir(), "rag-tester-e2e-nothing");
mkdirSync(nothing, { recursive: true });

/** Set TESTER_URL to test a tester that is already running, such as the one in Docker. */
const url = process.env.TESTER_URL;

export default defineConfig({
  testDir: "e2e",
  timeout: 90_000,
  expect: { timeout: 60_000 },
  workers: 2,
  reporter: "line",
  use: { trace: "off", colorScheme: process.env.THEME === "light" ? "light" : "dark", viewport: { width: 1440, height: 900 }, deviceScaleFactor: process.env.SHOTS ? 2 : 1 },
  webServer: url ? undefined : [server(4250, "--slow 5"), server(4251, "--variant missing_make_rule"), server(4252, `--pid-file ${workerPid}`), server(4253, `--data ${nothing}`)],
  projects: [
    { name: "correct", testMatch: "rehearsal.spec.ts", use: { baseURL: url ?? "http://localhost:4250" } },
    ...(url ? [] : [{ name: "broken", testMatch: "failure.spec.ts", use: { baseURL: "http://localhost:4251" } }, { name: "interrupted", testMatch: "continue.spec.ts", use: { baseURL: "http://localhost:4252" } }, { name: "history", testMatch: "history.spec.ts", use: { baseURL: "http://localhost:4253" } }]),
  ],
});
