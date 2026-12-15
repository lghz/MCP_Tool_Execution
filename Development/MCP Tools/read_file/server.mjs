import { z } from "zod";
import { readText, sampleFile, startTool } from "../lab.mjs";

await startTool({
  name: "read_file",
  directory: "files",
  description: "Read a UTF-8 text file from the local test workspace.",
  inputSchema: {
    path: z.string().describe("Test filename, such as sample.txt."),
    head: z.number().int().min(1).max(1000).optional().describe("Read the first N lines."),
    tail: z.number().int().min(1).max(1000).optional().describe("Read the last N lines."),
  },
  annotations: { readOnlyHint: true, destructiveHint: false, idempotentHint: true, openWorldHint: false },
  async run(folder, { path, head, tail }) {
    if (head !== undefined && tail !== undefined) {
      throw new Error("Use either head or tail.");
    }
    const content = await readText(sampleFile(folder, path, ".txt"));
    if (head === undefined && tail === undefined) return { path, content };
    const lines = content.match(/[^\n]*\n|[^\n]+$/g) ?? [];
    return { path, content: (head !== undefined ? lines.slice(0, head) : lines.slice(-tail)).join("") };
  },
});

