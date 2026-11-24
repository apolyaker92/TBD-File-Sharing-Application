# punchdrop media kit

Logo: Relay (custom), with thickness 10, length 108, head 36, angle 30°, gap 16, offset −4, soft corners and solid heads.
Colours: background #FAFAFA · main #0A0A0A · accent #2B7FFF. Dark theme: background #0A0A0A · main #FAFAFA · accent #2B7FFF.

All text is converted to outlines, so the SVGs open the same everywhere (Figma, Illustrator, browsers) without fonts installed.
Wordmark font: Archivo ExtraBold (800), tracking −3.5%. UI font: Inter.

## Folders
- 00-brand-sheet: overview boards (light and dark), as SVG and PNG
- 01-logo
  - mark: the symbol on its own. Use the for-light-bg or for-dark-bg version, or black, white or blue for one-colour use. PNGs are in png/.
  - lockup: mark plus name, in horizontal and stacked layouts, light and dark, plus one-colour black and white
  - wordmark: the name on its own
- 02-app-icon
  - ios: 1024×1024 full-bleed squares for App Store Connect / Xcode. iOS rounds the corners itself. Comes in light, dark and blue.
  - android: adaptive-icon foreground and background layers (432 px = 108 dp @4x, with the mark inside the 66 dp safe zone), plus a 512 px round fallback
  - web: PWA 192 and 512, plus apple-touch-icon 180
  - rounded: pre-rounded icons for marketing and presentations
- 03-favicon
  - favicon.svg switches automatically between light and dark with the browser
  - favicon.ico (16/32/48) and the PNGs for older browsers
- 04-ui: full Send screen mockups (light and dark), plus parts on their own: browser tab, sidebar, notification toast
- 05-social: Open Graph image 1200×630, GitHub social preview 1280×640, 400 px avatar
- 06-colors: CSS variables, JSON tokens, a swatch sheet and the exact Relay settings

## Suggested HTML
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="icon" href="/favicon.ico" sizes="any">
<link rel="apple-touch-icon" href="/apple-touch-icon-dark-180.png">

Note: the file names, sizes and share code in the UI mockups are sample content.
