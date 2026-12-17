import { writeFile } from "node:fs/promises";

async function metadata(name, version = "latest") {
  const response = await fetch(`https://registry.npmjs.org/${name}/${version}`);
  if (!response.ok) throw new Error(`${name}: ${response.status}`);
  return response.json();
}

async function packageInfo(name, suffix) {
  const { version } = await metadata(name);
  if (!/^\d+\.\d+\.\d+$/.test(version)) throw new Error(version);
  const { dist } = await metadata(name + suffix, version + (suffix ? "" : "-linux-x64"));
  return { version, url: dist.tarball, hash: dist.integrity };
}

const codex = await packageInfo("@openai/codex", "");
const claude = await packageInfo("@anthropic-ai/claude-code", "-linux-x64");
await writeFile("tools.json", JSON.stringify({ codex, claude }, null, 2) + "\n");
