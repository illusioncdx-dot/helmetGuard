// Local development starts the Python API and React together.
import { spawn } from "node:child_process";
import { existsSync } from "node:fs";
import path from "node:path";
const root = process.cwd();
const environmentPython = path.join(
  root,
  ".venv",
  process.platform === "win32" ? "Scripts/python.exe" : "bin/python",
);
const python =
  process.env.HELMETGUARD_PYTHON ||
  (existsSync(environmentPython) ? environmentPython : "python");
const api = spawn(
  python,
  ["-m", "uvicorn", "backend.app:app", "--host", "127.0.0.1", "--port", "8000"],
  { stdio: "inherit" },
);
const vite = spawn(
  process.execPath,
  [
    "node_modules/vite/bin/vite.js",
    "--host",
    "0.0.0.0",
    ...process.argv.slice(2),
  ],
  { stdio: "inherit" },
);
let closing = false;
let exitCode = 0;
let deadline;
function finishIfStopped() {
  const stopped = (child) =>
    child.exitCode !== null || child.signalCode !== null;
  if (closing && stopped(api) && stopped(vite)) {
    clearTimeout(deadline);
    process.exit(exitCode);
  }
}
function close(code = 0) {
  if (closing) {
    finishIfStopped();
    return;
  }
  closing = true;
  exitCode = code;
  api.kill("SIGTERM");
  vite.kill("SIGTERM");
  // Allow the API's 15-second worker shutdown before forcing child termination.
  deadline = setTimeout(() => {
    api.kill("SIGKILL");
    vite.kill("SIGKILL");
    process.exit(exitCode);
  }, 20000);
  finishIfStopped();
}
process.on("SIGINT", () => close());
process.on("SIGTERM", () => close());
api.on("error", (err) => {
  console.error("Could not start Python:", err.message);
  close(1);
});
vite.on("error", (err) => {
  console.error("Could not start React:", err.message);
  close(1);
});
api.on("exit", (code) => close(code || 0));
vite.on("exit", (code) => close(code || 0));
