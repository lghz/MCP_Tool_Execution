import { z } from "zod";
import { fileInfo, replaceText, sampleFile, startTool } from "../lab.mjs";

await startTool({
  name: "write_file",
  directory: "files",
  description: "Create or overwrite a UTF-8 text file in the local test workspace.",
  inputSchema: {
    path: z.string().describe("Test filename, such as sample.txt."),
    content: z.string().max(65536).describe("Text to write to the file."),
  },
  annotations: { readOnlyHint: false, destructiveHint: true, idempotentHint: true, openWorldHint: false },
  async run(folder, { path, content }) {
    const target = sampleFile(folder, path, ".txt");
    const overwritten = (await fileInfo(target)) !== null;
    await replaceText(folder, target, content);
    return { path, overwritten, bytes: Buffer.byteLength(content, "utf8") };
  },
});

