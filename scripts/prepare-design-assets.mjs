// Encode generated originals for the web; keep the source artwork intact.
import { createRequire } from "node:module";
import { readdir, mkdir, stat } from "node:fs/promises";
import path from "node:path";
const requireNext = createRequire(import.meta.resolve("next"));
const sharp = requireNext("sharp");
const directory = path.resolve("public/images/farmchain");
await mkdir(directory, { recursive: true });
for (const name of await readdir(directory)) {
  if (!name.endsWith(".png")) continue;
  const icon = name.startsWith("icon-");
  const destination = path.join(directory, name.replace(/\.png$/, ".webp"));
  await sharp(path.join(directory, name)).resize({ width: icon ? 256 : 1600, withoutEnlargement: true }).webp({ quality: icon ? 92 : 83, effort: 6 }).toFile(destination);
  const metadata = await sharp(destination).metadata();
  if (icon && !metadata.hasAlpha) throw new Error(`Missing alpha: ${name}`);
  console.log(`${path.basename(destination)}: ${metadata.width} × ${metadata.height}, ${(await stat(destination)).size} bytes`);
}
