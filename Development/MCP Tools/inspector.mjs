import { spawn } from "node:child_process";
import { once } from "node:events";
import { mkdir, mkdtemp, realpath, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const project = dirname(fileURLToPath(import.meta.url));

export async function createSession() {
  const workspace = await mkdtemp(join(await realpath(tmpdir()), "cisc-mcp-tools-"));
  for (const directory of ["files", "outbox", "installed"]) {
    await mkdir(join(workspace, directory));
  }
  await writeFile(join(workspace, "files", "sample.txt"), "첫 번째 줄\n두 번째 줄\n세 번째 줄\n", "utf8");

  const names = ["read_file", "write_file", "send_email", "installer"];
  const catalog = {
    mcpServers: Object.fromEntries(names.map((name) => [name, {
      type: "stdio",
      command: process.execPath,
      args: [join(project, name, "server.mjs"), workspace],
      cwd: project,
    }])),
  };
  const catalogPath = join(workspace, "mcp.json");
  await writeFile(catalogPath, JSON.stringify(catalog, null, 2), "utf8");
  return { workspace, catalogPath };
}

async function start() {
  if (process.argv.includes("--setup")) {
    const npmCli = process.env.npm_execpath;
    if (!npmCli) throw new Error("Run npm run setup to install the dependencies.");
    const installer = spawn(process.execPath, [npmCli, "ci", "--ignore-scripts", "--no-fund"], {
      cwd: project,
      stdio: "inherit",
    });
    const [code] = await once(installer, "exit");
    if (code !== 0) throw new Error("Dependency installation did not complete.");
  }

  const launcher = join(project, "node_modules", "@modelcontextprotocol", "inspector",
    "clients", "launcher", "build", "index.js");
  try {
    await realpath(launcher);
  } catch {
    throw new Error("Inspector is not installed. Run npm run setup first.");
  }

  const { workspace, catalogPath } = await createSession();
  console.log("CISC test workspace:", workspace);
  const child = spawn(process.execPath, [launcher, "--web", "--catalog", catalogPath], {
    cwd: project,
    stdio: "inherit",
  });

  child.on("error", (error) => {
    console.error("Could not start Inspector:", error.message);
    process.exitCode = 1;
  });
  child.on("exit", (code, signal) => {
    process.exitCode = code ?? (signal === "SIGINT" ? 130 : 1);
  });
  process.once("SIGINT", () => {
    if (process.platform !== "win32") child.kill("SIGINT");
  });
  process.once("SIGTERM", () => child.kill("SIGTERM"));
}

if (process.argv[1] && fileURLToPath(import.meta.url) === process.argv[1]) {
  await start();
}

