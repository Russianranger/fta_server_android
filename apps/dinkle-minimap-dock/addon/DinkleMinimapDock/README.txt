Dinkle Minimap Dock v2.2
Author: Dinkledork

Install:
1. Keep the DinkleMinimapDock folder in your World of Warcraft 3.3.5a Interface\AddOns folder.
2. Type /reload to load updated files. Restart WoW if installing the addon for the first time.

What it does:
- Replaces the old around-the-minimap button organizer with a compact launcher drawer.
- Automatically finds supported add-on minimap buttons, including LibDBIcon launchers.
- Rechecks for new launchers when add-ons load and during play, then reflows them into a clean grid.
- Opens inward from the nearest screen edge, including when the dock is at the right or bottom of the screen.
- Leaves Blizzard minimap controls and world-map/node markers alone.
- Excludes Questie quest pins and their glows, while keeping the Questie launcher.
- Rechecks pooled Questie frames and returns any captured marker to its original parent.
- Does not depend on ElvUI or another addon skin.

Controls:
- Left-click the nine-dot button to open or close the drawer.
- Shift-drag the nine-dot button to move it. Its position persists per character.
- Right-click the button to rescan immediately.

Commands:
/dinkledock
/dmd
/dinkledock scan
/dinkledock reset
/dinkledock show
/dinkledock hide
/dinkledock help

Saved variables:
- DinkleMinimapDockDB stores the per-character position and open state.
- The v1.5 SquareMinimapIconsDB table is no longer used and is left untouched.

Updating from v2.1:
- Type /reload after copying the updated files. This also clears quest pins captured by the old version.
