import { createRequire } from "node:module";
import { copyFile, mkdir, readFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";

const require = createRequire(import.meta.url);
const packagePath = require.resolve("maplibre-gl/package.json");
const packageRoot = path.dirname(packagePath);
const { version } = JSON.parse(await readFile(packagePath, "utf8"));
const projectRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const destination = path.join(projectRoot, "public", "vendor", "maplibre", version);
await mkdir(destination, { recursive: true });
// The module worker imports its sibling shared module. Both must remain together.
for (const asset of ["maplibre-gl-worker.mjs", "maplibre-gl-shared.mjs"]) {
  await copyFile(path.join(packageRoot, "dist", asset), path.join(destination, asset));
}
await copyFile(path.join(packageRoot, "LICENSE.txt"), path.join(destination, "LICENSE.txt"));
console.log(`MapLibre ${version}: worker and shared module ready.`);
