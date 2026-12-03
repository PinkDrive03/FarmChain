# FarmChain mascot — Rive source prototype

This Rive CLI project keeps the supplied transparent PNG artwork unchanged and animates complete poses. It does not invent or redraw facial features, limbs, scarf, or backpack.

## State machine contract

The state machine is named `Mascot State Machine`. Its numeric `state` input uses:

- `0` — idle
- `1` — wave
- `2` — speak
- `3` — thinking
- `4` — excited
- `5` — success
- `6` — warning
- `7` — error

The eight timelines are present in `scene.rml` and are verified with Rive CLI 1.9.2.

## Current rig limitation

The supplied files are flattened 1200×1200 PNG images. They do not contain separate editable layers for the leaves, eyes, eyelids, mouth, arms, body, legs, scarf, or backpack. The Rive prototype therefore switches between original pose images and animates whole-character transforms. A production mesh/bone rig needs layered PSD/SVG source artwork or manually approved part masks.

## Commands

```powershell
& "$env:USERPROFILE\.rive\bin\rive.exe" . --verify
& "$env:USERPROFILE\.rive\bin\rive.exe" inspect . --summary
& "$env:USERPROFILE\.rive\bin\rive.exe" . --screenshot --advance=1
```

Publishing a signed runtime `.riv` requires `rive login`. Until a layered source and signed export are available, the Next.js application uses the Motion for React implementation in `components/mascot/farmchain-mascot.tsx`.
