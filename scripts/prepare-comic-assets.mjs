// Web-sized copies of the existing Mầm Mơ artwork; originals remain unchanged.
import { createRequire } from "node:module";
import { mkdir, stat } from "node:fs/promises";
import path from "node:path";
const sharp = createRequire(import.meta.resolve("next"))("sharp");
const directory = path.resolve("public/mascots/comic");
await mkdir(directory, { recursive: true });
const assets = { welcome: "01_chao_mung", farmer: "02_nong_ho_thu_hoach", packer: "03_thu_mua_dong_goi", qa: "04_qa_kiem_dinh", buyer: "06_nguoi_mua_quet_qr" };
for (const [name, source] of Object.entries(assets)) {
  const destination = path.join(directory, `${name}.webp`);
  await sharp(path.resolve(`public/mascots/${source}.png`)).resize({ width: 800, withoutEnlargement: true }).webp({ quality: 88, effort: 6 }).toFile(destination);
  if (!(await sharp(destination).metadata()).hasAlpha) throw new Error(`Missing transparency: ${name}`);
  console.log(`${name}: ${(await stat(destination)).size} bytes`);
}
