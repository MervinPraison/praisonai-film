# Bundled fonts

Every page draws its text with these files, never with the machine's own fonts, so the Mac and the Linux boxes lay out
the same text the same way (a system font differs per machine: "Avenir Next" exists only on macOS). They are inlined
into the page by `src/fonts.js`, which `tools/build_fonts.py` generates; each face is also registered under the names
the pages already ask for, so the core engine (`src/engine.js`) uses them too.

| File | Family in the page | Also answers to | Upstream (google/fonts, `main`, 21 Nov 2026) | Upstream sha256 | Licence |
|---|---|---|---|---|---|
| `pm-sans.woff2` | `PM Sans` | `Avenir Next`, `Trebuchet MS` | Nunito Sans 3.101, `ofl/nunitosans/NunitoSans[YTLC,opsz,wdth,wght].ttf` | `f934d7142fb4784bf828da485b7dcbd90c0c80d514e9d49a5da0ed3a1ae2491d` | SIL OFL 1.1, `OFL-NunitoSans.txt` |
| `pm-mono.woff2` | `PM Mono` | `ui-monospace`, `SFMono-Regular`, `Menlo` | JetBrains Mono 2.211, `ofl/jetbrainsmono/JetBrainsMono[wght].ttf` | `48715a42ec242c21e9f02692891e147d022299a52e48d5e413e1a942193ffeda` | SIL OFL 1.1, `OFL-JetBrainsMono.txt` |
| `pm-inter.woff2` | `Inter` | `Helvetica Neue`, `Arial` | Inter 4.001, `ofl/inter/Inter[opsz,wght].ttf` | `29160a80ff49ddcab2c97711247e08b1fab27a484a329ce8b813d820dc559031` | SIL OFL 1.1, `OFL-Inter.txt` |

Each file is the upstream variable font cut down by `tools/build_fonts.py --from DIR`: Latin, Latin-1, Latin
Extended-A, punctuation, arrows and a few symbols (`UNICODES` there); the weight axis kept (100-1000), the other axes
pinned (Nunito Sans: width 100, optical size 12, YTLC 500; Inter: optical size 14). The OFL allows bundling and
modifying; the modified files keep the upstream copyright and licence, and none of these families has a Reserved Font
Name. A character outside the subset falls back to a system font (and can then differ per machine): add its range to
`UNICODES` and rebuild.

Rebuild: download the three upstream files into DIR, `python3 tools/build_fonts.py --from DIR`; after editing only the
`src/fonts.js` template, `python3 tools/build_fonts.py`.
