# Vendored assets

Files used only to draw the README figures. They are copied here so the figures can be redrawn offline and the output
is identical on every machine.

| Folder | What | Source | License |
|---|---|---|---|
| `tabler-icons/` | outline SVG icons used on the cards | [Tabler Icons](https://github.com/tabler/tabler-icons) | MIT, see `tabler-icons/LICENSE` |
| `fonts/` | Inter (labels) and JetBrains Mono (terminal text), Latin subset, weights 400 to 700, as WOFF | [Inter](https://github.com/rsms/inter), [JetBrains Mono](https://github.com/JetBrains/JetBrainsMono) through [Fontsource](https://fontsource.org/) | SIL Open Font License 1.1, see `fonts/LICENSE-inter.txt` and `fonts/LICENSE-jetbrains-mono.txt` |

The scripts in `scripts/visuals/` read these files and outline the text into SVG paths, so no font has to be installed
to view a figure. No company or product logo is used anywhere in the figures.

To add an icon, copy its SVG from the Tabler `icons/outline/` folder into `tabler-icons/`, then give it a concept key in
`scripts/visuals/concepts.py`. Figures ask for icons by concept, never by file name, and a test fails if two concepts
share an icon or if a vendored icon is not used by any concept.
