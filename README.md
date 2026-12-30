# Verdant Lite — Free Procedural 3D Ivy & Moss for Blender 4.2 – 5.3+

**Verdant Lite** is a lightweight, open-source (GPL-3.0) Blender extension for growing procedural 3D ivy and moss directly across curved or complex geometry — without external texture packs or flat billboard cards.

![Verdant Lite Before & After](assets/verdant_lite_cover.png)

## Why I Built This

Blender's legacy `IvyGen` was removed from the default install in 4.2+, and older Geometry Nodes vine add-ons broke when Blender 5.3 moved `NodesModifier` socket access to `properties.inputs` and changed `Resample Curve` modes to menu sockets. Verdant Lite is written natively for **Blender 4.2 through 5.3+** (both **EEVEE Next** and **Cycles**).

## Included Free Features

- **BVHTree 3D Surface-Crawling Solver**: Tracks evaluated mesh geometry (including active modifiers) with organic meandering, upward phototropism, secondary branching, and natural stem tapering.
- **2 Sculpted Procedural Species**:
  - **Classic English Ivy**: Smooth 3-lobe curved leaf geometry with midrib crease and waxy AgX-calibrated shading.
  - **Velvet Forest Moss**: Multi-tier moss rosettes clinging naturally to crevices and stone.
- **Interactive Click-to-Plant & Cursor Growth**: Left-click directly on any mesh in the 3D Viewport to sprout roots, or grow from the 3D Cursor.
- **Live Non-Destructive Controls**: Keyframeable `Growth Progress (0% -> 100%)` for time-lapse growth animations, `Leaf Scale`, `Leaf Spacing`, `Stem Thickness`, and real-time 4D Noise `Wind Sway`.

## Installation (Blender 4.2 – 5.3+)

1. Download `polyforge_verdant_lite-1.0.0.zip` from the [Releases](https://github.com/PolyForgeWorks/Verdant-Lite/releases) page (or [itch.io](https://polyforgeworks.itch.io/verdant-lite) / [Gumroad](https://polyforgeworks.gumroad.com/l/verdant-lite)).
2. In Blender, open **Edit > Preferences > Get Extensions**.
3. Click the top-right dropdown arrow (`v`) and choose **Install from Disk...**.
4. Select the zip file, press **N** in the 3D Viewport, and open the **Verdant** tab.

## Species Gallery (Lite vs Pro)

![Verdant Species Showcase](assets/verdant_species_grid.png)

If you need more species or game-engine export tools, **Verdant Pro** adds 6 more procedural species (Autumn Crimson Ivy, Blooming Sakura Vine, Hanging Jungle Vines with gravity detachment, Bioluminescent Alien Vines, Dark Thorny Briars, Hanging Spanish Moss), a live Seasonal Shift slider, Custom Curve dressing, and 1-click Freeze to Game Mesh for UE5/Unity/Godot. Lite users get 25% off (`$14.25` with code `VERDANT25`) on [Gumroad](https://polyforgeworks.gumroad.com/l/verdant-pro/VERDANT25).

## Feedback & Bug Reports

Found a bug or have a Blender 5.x compatibility note? Open a [GitHub Issue](https://github.com/PolyForgeWorks/Verdant-Lite/issues) or email `codesummer369@gmail.com`.

## License

GNU General Public License v3.0 or later (`GPL-3.0-or-later`).
