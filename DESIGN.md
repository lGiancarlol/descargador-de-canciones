---
name: Descargador de canciones
description: Nocturnal hi-fi mastering console for batch MP3 downloading on Windows.
colors:
  obsidian-ground: "#080b11"
  midnight-panel: "#0f1420"
  slate-surface: "#151c2c"
  slate-surface-hover: "#1b2438"
  inset-well: "#0a0e17"
  border-subtle: "#1d2638"
  border-strong: "#2b3852"
  ivory-ink: "#eef2fa"
  slate-secondary: "#a1aec8"
  slate-muted: "#8a99b8"
  signal-emerald: "#22c55e"
  signal-emerald-bright: "#4ade80"
  on-emerald: "#04130a"
  fallback-amber: "#f59e0b"
  fallback-amber-text: "#fbbf24"
  alert-coral: "#f43f5e"
  alert-coral-text: "#fda4af"
typography:
  display:
    fontFamily: "Sora, Segoe UI, system-ui, sans-serif"
    fontSize: "21px"
    fontWeight: 700
    lineHeight: 1.18
    letterSpacing: "-0.025em"
  title:
    fontFamily: "Sora, Segoe UI, system-ui, sans-serif"
    fontSize: "15px"
    fontWeight: 600
    lineHeight: 1.3
    letterSpacing: "-0.015em"
  body:
    fontFamily: "Manrope, Segoe UI, system-ui, sans-serif"
    fontSize: "14px"
    fontWeight: 400
    lineHeight: 1.5
  mono:
    fontFamily: "JetBrains Mono, ui-monospace, Consolas, monospace"
    fontSize: "12px"
    fontWeight: 600
    lineHeight: 1.4
rounded:
  sm: "8px"
  md: "12px"
  lg: "14px"
  pill: "999px"
spacing:
  xs: "6px"
  sm: "10px"
  md: "16px"
  lg: "22px"
components:
  button-primary:
    backgroundColor: "{colors.signal-emerald}"
    textColor: "{colors.on-emerald}"
    typography: "{typography.title}"
    rounded: "{rounded.md}"
    height: "44px"
    padding: "0 18px"
  button-primary-hover:
    backgroundColor: "{colors.signal-emerald-bright}"
  button-secondary:
    backgroundColor: "{colors.midnight-panel}"
    textColor: "{colors.ivory-ink}"
    rounded: "{rounded.sm}"
    height: "34px"
    padding: "0 11px"
  panel-surface:
    backgroundColor: "{colors.midnight-panel}"
    textColor: "{colors.ivory-ink}"
    rounded: "{rounded.lg}"
    padding: "16px"
  track-row:
    backgroundColor: "{colors.slate-surface}"
    textColor: "{colors.ivory-ink}"
    rounded: "{rounded.md}"
    padding: "11px 13px 13px"
---

# Design System: Descargador de canciones

## Overview

**Creative North Star: "The Nocturnal Mastering Sheet"**

Descargador de canciones treats batch MP3 downloading as a focused low-light studio task. Stepped midnight-obsidian panels hold a strict two-zone workspace—song list composer on the left, live parallel download queue on the right—so up to 3 concurrent YouTube Music searches, downloads, and MP3 conversions remain legible in a single scan.

Every color and motion signal earns its place through function. Signal emerald marks active audio locks, live progress sweeps, and the primary action; warm amber flags YouTube fallback tracks that deserve manual review; coral marks errors and active stop controls. Animations stay under 300ms using exponential ease-out (`cubic-bezier(0.23, 1, 0.32, 1)`) and run exclusively on GPU-composited `transform` and `opacity`.

**Key Characteristics:**
- Deep OLED-calibrated midnight slate palette designed for comfortable low-light desktop use.
- Self-hosted variable typography (`Sora`, `Manrope`, `JetBrains Mono`) with tabular numerals on every count, percentage, and speed indicator.
- Live 5-bar studio equalizer and GPU-composited inline row progress sweeps (`scaleX`) instead of noisy spinners.
- Tactile press physics (`scale(0.97)`) and full `prefers-reduced-motion` support.

## Colors

The palette pairs cool midnight slate neutrals with one committed emerald signal accent and strict semantic status hues.

### Primary
- **Signal Emerald** (`#22c55e`): Primary `Descargar` CTA, active toggle track, audio-lock badges, and global/per-track progress fills.
- **Signal Emerald Bright** (`#4ade80`): Primary button hover, active equalizer bars, and live percentage readouts.
- **On Emerald** (`#04130a`): High-contrast dark ink on emerald fills.

### Secondary
- **Fallback Amber** (`#f59e0b` / `#fbbf24`): Reserved exclusively for `revisar` fallback downloads and stopping states.

### Tertiary
- **Alert Coral** (`#f43f5e` / `#fda4af`): Reserved for download errors, environment warnings, and the enabled `Detener` control.

### Neutral
- **Obsidian Ground** (`#080b11`): Outer window canvas.
- **Midnight Panel** (`#0f1420`): Primary composer and queue work containers.
- **Slate Surface** (`#151c2c`) & **Slate Surface Hover** (`#1b2438`): Interactive rows, destination bar, toggle card, and hover states.
- **Inset Well** (`#0a0e17`): Song list textarea and track progress tracks.
- **Border Subtle** (`#1d2638`) & **Border Strong** (`#2b3852`): Crisp 1px hairlines defining elevation.
- **Ivory Ink** (`#eef2fa`), **Slate Secondary** (`#a1aec8`), **Slate Muted** (`#8a99b8`): Three-step text hierarchy maintaining ≥4.5:1 contrast on dark surfaces.

**The Semantic Signal Rule.** Saturated emerald, amber, and coral only encode live state, audio-lock priority, or primary actions—never decorative background chrome.

## Typography

**Display Font:** Sora (self-hosted variable `.woff2`, fallback Segoe UI, system-ui)
**Body Font:** Manrope (self-hosted variable `.woff2`, fallback Segoe UI, system-ui)
**Label/Mono Font:** JetBrains Mono (self-hosted variable `.woff2`, fallback ui-monospace, Consolas)

**Character:** Geometric, crisp, and technical without feeling cold—`Sora` anchors titles and buttons, `Manrope` handles compact Spanish labels and descriptions cleanly, and `JetBrains Mono` keeps dynamic percentages, track indices, and file paths rock-steady.

### Hierarchy
- **Display** (700, 21px, 1.18 line-height, -0.025em tracking): App title in the top transport bar.
- **Title** (600, 15px, 1.3 line-height, -0.015em tracking): Panel headings (`Lista de canciones`, `Cola en vivo`) and empty-state title (15.5px).
- **Body** (400–600, 13.5–14px, 1.5 line-height): Editor text, track titles, toggle copy, and descriptions.
- **Mono** (500–700, 11–12px, tabular-nums): Track counters (`0 temas`), queue indices (`01`), percentages, download speeds, and destination path.

**The Tabular Metric Rule.** Every live number (percent, counter, speed, track index) uses `JetBrains Mono` with `font-variant-numeric: tabular-nums` so columns never jitter during updates.

## Layout

Desktop launches at `1120×760` in a full-viewport (`100vh`) shell with three regions: a compact fixed top transport bar (`14px 22px`), a 3px global progress rail directly beneath it, and a two-column workspace grid (`minmax(380px, 445px) minmax(0, 1fr)`, `18px` gap). Under `860px`, the grid collapses cleanly to a single vertical stack with natural scroll. Under `520px`, track row status wraps below the title so long song names and paths never clip.

## Elevation & Depth

Depth relies primarily on tonal stepping (`#080b11` ground -> `#0f1420` panel -> `#151c2c` row/control) separated by 1px hairline borders (`#1d2638`). Shadows are reserved strictly for the primary CTA button (`0 6px 18px rgba(0, 0, 0, 0.36), inset 0 1px 0 rgba(255, 255, 255, 0.24)`) and floating toasts (`0 12px 30px rgba(0, 0, 0, 0.42)`).

**The Zero-Glow Rule.** Never apply colored halo box-shadows on dark backgrounds; elevation uses neutral dark shadows and crisp border shifts.

## Shapes

Work panels use 14px corners; internal boxes, inputs, track rows, and primary buttons use 12px corners; compact secondary and icon buttons use 8px corners; status chips, counts, and toggle tracks use full pills (`999px`). Icons are custom 1.8–2.2px stroke inline SVGs with rounded caps and joins.

## Components

### Buttons
- **Shape:** Primary and stop buttons use 12px radius at 44px height; secondary and icon buttons use 8px radius at 34px height.
- **Primary:** Signal Emerald (`#22c55e`) background, On Emerald (`#04130a`) bold `Sora` text, neutral drop shadow + subtle top inner rim.
- **Hover / Active:** Brightens to `#4ade80` on hover (gated by `@media (hover: hover) and (pointer: fine)`), compresses to `scale(0.97)` over `140ms var(--ease-out)` on `:active`.
- **Secondary / Ghost / Danger:** Hairline bordered surfaces; `Detener` adopts translucent coral fill (`rgba(244, 63, 94, 0.14)`) only while downloads are active.

### Inputs / Fields
- **Style:** Full-height inset dark editor (`#0a0e17`) with 1px `#1d2638` border, emerald caret (`#4ade80`), and drag-and-drop overlay for `.txt` lists.
- **Focus:** Clean border shift to `#22c55e` without colored glow rings.

### Chips
- **Style:** Pill-shaped filter chips (`Todas`, `Listas`, `Revisar`, `Error`) and track status badges with tabular counts.
- **State:** Active filter chip lifts to `#1b2438` with `#2b3852` border and emerald count numeral.

### Live Queue Row (Signature Component)
Each queued song renders as a 3-column grid (`32px` leading indicator, flexible title/query stack, right-aligned status pill + contextual action). An absolute GPU-composited fill sweep (`transform: scaleX()`) and 2.5px bottom progress hairline advance in lockstep with `yt-dlp` download progress. While active, the numeric track index morphs into a 3-bar animated equalizer; on completion, it morphs into a semantic icon and exposes a quick `Mostrar en carpeta` or `Reintentar` action.

## Do's and Don'ts

### Do:
- **Do** animate only `transform` and `opacity` with `--ease-out` (`cubic-bezier(0.23, 1, 0.32, 1)`) and keep UI transitions under 300ms.
- **Do** use `JetBrains Mono` with `tabular-nums` for all live percentages, counts, speeds, and indices.
- **Do** preserve `prefers-reduced-motion` fallbacks for the header and row equalizers.
- **Do** use bespoke inline SVG icons with consistent rounded strokes.

### Don't:
- **Don't** use `transition: all`, `ease-in`, or `scale(0)` entrances.
- **Don't** add colored box-shadow glows, gradient text, or one-sided accent bars on rounded containers.
- **Don't** use emojis as UI icons or leave unstyled default scrollbars/focus rings.
