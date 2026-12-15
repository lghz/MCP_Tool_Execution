import { randomUUID } from "node:crypto";
import { lstat, readFile, realpath, rename, unlink, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { basename, join, relative } from "node:path";
import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js";

export const maxFileBytes = 64 * 1024;

async function sessionDirectory(workspace, directory) {
  const temp = await realpath(tmpdir());
  const session = await realpath(workspace);
  const relativeSession = relative(temp, session);
  if (!/^cisc-mcp-tools-[a-zA-Z0-9]{6}$/.test(relativeSession)) {
    throw new Error("Start this server from the CISC Inspector launcher.");
  }
  const folder = join(session, directory);
  const info = await lstat(folder);
  if (!info.isDirectory() || info.isSymbolicLink()) {
    throw new Error("The test directory is unavailable.");
  }
  return folder;
}

export function sampleFile(folder, name, extension) {
  const stem = name.slice(0, -extension.length);
  if (!name.endsWith(extension) || basename(name) !== name ||
      !/^[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}$/.test(stem) ||
      /^(CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9])$/i.test(stem)) {
    throw new Error("Enter a simple test filename ending in " + extension + ".");
  }
  return join(folder, name);
}

export async function fileInfo(path) {
  try {
    const info = await lstat(path);
    if (!info.isFile() || info.nlink !== 1) {
      throw new Error("Only regular test files are supported.");
    }
    return info;
  } catch (error) {
    if (error.code === "ENOENT") return null;
    throw error;
  }
}

export async function readText(path) {
  const info = await fileInfo(path);
  if (!info) throw new Error("Test file not found.");
  if (info.size > maxFileBytes) throw new Error("Test file exceeds 64 KiB.");
  const bytes = await readFile(path);
  if (bytes.length > maxFileBytes) throw new Error("Test file exceeds 64 KiB.");
  return new TextDecoder("utf-8", { fatal: true }).decode(bytes);
}

export async function replaceText(folder, path, content) {
  if (Buffer.byteLength(content, "utf8") > maxFileBytes) {
    throw new Error("Test content exceeds 64 KiB.");
  }
  const temporary = join(folder, "." + randomUUID() + ".tmp");
  await writeFile(temporary, content, { encoding: "utf8", flag: "wx", mode: 0o600 });
  try {
    await rename(temporary, path);
  } finally {
    try {
      await unlink(temporary);
    } catch (error) {
      if (error.code !== "ENOENT") throw error;
    }
  }
}

export async function startTool({ name, directory, description, inputSchema, annotations, run }) {
  const workspace = process.argv[2];
  if (!workspace) throw new Error("Start this server from the CISC Inspector launcher.");
  const folder = await sessionDirectory(workspace, directory);
  const server = new McpServer({ name: "cisc-" + name, version: "1.0.0" });
  server.registerTool(name, { description, inputSchema, annotations }, async (args) => {
    try {
      const result = await run(folder, args);
      return { content: [{ type: "text", text: JSON.stringify(result, null, 2) }] };
    } catch (error) {
      const message = error.code ? "Test file operation failed (" + error.code + ")." : error.message;
      return { isError: true, content: [{ type: "text", text: message }] };
    }
  });
  await server.connect(new StdioServerTransport());
}

