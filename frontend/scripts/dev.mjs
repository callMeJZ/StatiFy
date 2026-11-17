import { spawn } from "node:child_process";
import { existsSync } from "node:fs";
import { createServer } from "node:net";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { loadEnv } from "vite";

const frontend = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const backend = resolve(frontend, "../backend");
const env = { ...loadEnv("development", frontend, ""), ...process.env };
const apiUrl = new URL(env.VITE_API_BASE_URL || "http://localhost:8000/api");
const children = [];
let stopping = false;

async function stop(code = 0) {
  if (stopping) return;
  stopping = true;
  await Promise.all(children.filter(child => child.exitCode === null && child.pid).map(child => {
    if (process.platform !== "win32") { child.kill("SIGTERM"); return; }
    return new Promise(done => {
      const kill = spawn("taskkill", ["/PID", String(child.pid), "/T", "/F"], { windowsHide: true, stdio: "ignore" });
      kill.on("error", done);
      kill.on("exit", done);
    });
  }));
  process.exit(code);
}
process.on("SIGINT", () => void stop());
process.on("SIGTERM", () => void stop());

function portAvailable(port) {
  return new Promise((done, reject) => {
    const server = createServer();
    server.once("error", error => error.code === "EADDRINUSE" ? done(false) : reject(error));
    server.listen(port, "127.0.0.1", () => server.close(() => done(true)));
  });
}

async function healthy(url) {
  try {
    const response = await fetch(url, { signal: AbortSignal.timeout(1500) });
    return response.ok && (await response.json()).status === "ok";
  } catch { return false; }
}

try {
  if (["localhost", "127.0.0.1"].includes(apiUrl.hostname) && apiUrl.protocol === "http:") {
    const port = Number(apiUrl.port || 80);
    const healthUrl = `http://127.0.0.1:${port}${apiUrl.pathname.replace(/\/$/, "")}/health`;
    if (await healthy(healthUrl)) {
      console.log(`Using the existing StatiFy backend on port ${port}.`);
    } else {
      if (!await portAvailable(port)) throw new Error(`Port ${port} is occupied, but the StatiFy health check failed. Check the existing service before starting again.`);
      const python = resolve(backend, process.platform === "win32" ? ".venv/Scripts/python.exe" : ".venv/bin/python");
      if (!existsSync(python)) throw new Error("Backend virtual environment is missing. Complete the backend setup in README.md first.");
      const child = spawn(python, ["-m", "uvicorn", "app.main:app", "--reload", "--host", "127.0.0.1", "--port", String(port)], { cwd: backend, stdio: "inherit", windowsHide: true });
      children.push(child);
      let failure;
      child.on("error", error => { failure = error; });
      child.on("exit", code => { if (!stopping) void stop(code || 1); });
      const deadline = Date.now() + 30000;
      while (!await healthy(healthUrl)) {
        if (failure) throw failure;
        if (Date.now() > deadline) throw new Error("Backend did not start within 30 seconds. Check the startup error above and backend/.env.");
        await new Promise(done => setTimeout(done, 250));
      }
      console.log(`StatiFy backend is ready on port ${port}.`);
    }
  }
  const vite = spawn(process.execPath, [resolve(frontend, "node_modules/vite/bin/vite.js"), ...process.argv.slice(2)], { cwd: frontend, stdio: "inherit", windowsHide: true });
  children.push(vite);
  vite.on("error", error => { console.error(error.message); void stop(1); });
  vite.on("exit", code => { if (!stopping) void stop(code ?? 1); });
} catch (error) {
  console.error(error.message);
  await stop(1);
}
