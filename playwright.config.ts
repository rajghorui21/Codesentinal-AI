import { defineConfig } from "@playwright/test";
import { randomUUID } from "node:crypto";
import { existsSync } from "node:fs";
const docker = process.env.TEST_LOCAL_DOCKER === "1";
const python =
  process.platform === "win32" && existsSync(".venv/Scripts/python.exe")
    ? ".venv\\Scripts\\python.exe"
    : "python";
export default defineConfig({
  testDir: "./e2e",
  workers: 1,
  timeout: 90000,
  webServer: docker
    ? undefined
    : {
        command: python + " -m uvicorn backend.app.main:app --port 8149",
        url: "http://127.0.0.1:8149/api/health",
        timeout: 60000,
        env: {
          PYTHONPATH: "",
          DATABASE_URL: "sqlite:///./demo-" + randomUUID() + ".db",
          PUBLIC_URL: "",
          GITHUB_CLIENT_ID: "",
          GITHUB_OWNER_ID: "",
          GITHUB_APP_ID: "",
          WEBHOOK_SECRET: "",
          GITHUB_TOKEN: "",
          OPENAI_API_KEY: "",
        },
      },
  use: {
    channel: process.platform === "win32" ? "msedge" : undefined,
    baseURL: docker ? "http://127.0.0.1:8160" : "http://127.0.0.1:8149",
    viewport: { width: 1440, height: 1050 },
    video: { mode: "on", size: { width: 1440, height: 1050 } },
  },
});
