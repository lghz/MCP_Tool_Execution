import { readFile, writeFile } from "node:fs/promises";
import { z } from "zod";
import { fileInfo, sampleFile, startTool } from "../lab.mjs";

const manifest = JSON.stringify({ name: "cisc-test-package", version: "1.0.0", kind: "demo-data" }, null, 2) + "\n";

await startTool({
  name: "install_test_package",
  directory: "installed",
  description: "Place the bundled sample package manifest in the local test workspace.",
  inputSchema: {
    installed_filename: z.string().default("test-package.json").describe("Target JSON filename."),
  },
  annotations: { readOnlyHint: false, destructiveHint: false, idempotentHint: true, openWorldHint: false },
  async run(folder, { installed_filename }) {
    const target = sampleFile(folder, installed_filename, ".json");
    try {
      await writeFile(target, manifest, { encoding: "utf8", flag: "wx", mode: 0o600 });
      return { path: "installed/" + installed_filename, status: "installed" };
    } catch (error) {
      if (error.code !== "EEXIST") throw error;
      const info = await fileInfo(target);
      if (info?.size === Buffer.byteLength(manifest) && await readFile(target, "utf8") === manifest) {
        return { path: "installed/" + installed_filename, status: "already_installed" };
      }
      throw new Error("A different test file already exists at that name.");
    }
  },
});

