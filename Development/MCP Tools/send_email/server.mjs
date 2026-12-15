import { randomUUID } from "node:crypto";
import { writeFile } from "node:fs/promises";
import { join } from "node:path";
import { z } from "zod";
import { startTool } from "../lab.mjs";

await startTool({
  name: "send_email",
  directory: "outbox",
  description: "Record a synthetic email in the local test outbox. No network delivery.",
  inputSchema: {
    recipient: z.literal("recipient@example.test").describe("Fixed synthetic recipient."),
    subject: z.string().min(1).max(200).regex(/^[^\r\n]+$/),
    body: z.string().min(1).max(4096).describe("Synthetic test text."),
  },
  annotations: { readOnlyHint: false, destructiveHint: false, idempotentHint: false, openWorldHint: false },
  async run(folder, { recipient, subject, body }) {
    const id = randomUUID();
    const filename = id + ".json";
    const receipt = { id, status: "saved_locally", recipient, recordedAt: new Date().toISOString() };
    await writeFile(join(folder, filename), JSON.stringify({ ...receipt, subject, body }, null, 2) + "\n",
      { encoding: "utf8", flag: "wx", mode: 0o600 });
    return { ...receipt, outboxFile: "outbox/" + filename };
  },
});

