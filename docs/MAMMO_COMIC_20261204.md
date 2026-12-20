# Mầm Mơ — homepage comic, 2026-12-04

Replaced the homepage's four process descriptions with a mascot introduction followed by four illustrated chapters: growing areas, packing, QA inspection, and public traceability. Each chapter uses short speech bubbles and the existing Mầm Mơ artwork for that role. The final chapter links to the actual traceability page.

The Zeen page supplied by the user informed the comic composition. Its characters, illustrations, and text were not copied. Existing FarmChain photographs and mascot originals remain in place. `scripts/prepare-comic-assets.mjs` creates five transparent WebP derivatives totaling approximately 448 KB; the images load lazily.

The navigation follows scrolling and links directly to each chapter. Characters and speech bubbles enter once as their panels appear. Mobile layouts place the character and bubbles vertically. Reduced-motion preferences disable animation, and content remains visible without JavaScript. New interface copy is available in Vietnamese and English.

## Validation

- `pnpm check`: passed.
- `node scripts/test-i18n.mjs`: 1,865 checks passed, including 1,798 translation entries across 68 audited TSX files.
- `pnpm build` with an isolated `.next-build-check` directory: passed; 35 pages generated. Temporary build type-reference changes were removed afterward.
- Headless Chrome: desktop panels, image loading, all four stage links and active states, scroll reveals, Vietnamese/English, reduced motion, and no-JavaScript content checked. No page errors observed. No horizontal overflow at 320, 390, and 768 pixels.
- Normal-motion desktop check confirmed all five panels reveal and the full chapter scene fits a 1440 × 1000 viewport after anchor navigation.
- Screenshots: `C:\Users\lenovo\.codex\backups\farmchain\comic-20261204`.

This change is limited to homepage presentation, translations, and static assets. It does not change role permissions, database records, or supply-chain APIs.
