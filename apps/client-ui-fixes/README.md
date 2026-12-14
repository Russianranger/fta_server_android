# Welcome tutorial logo sizing

The active Patch-I.mpq contains a 1024 by 512 replacement for
`Interface/TutorialFrame/UI-TutorialFrame-Logo.blp`. The stock asset is 256 by 128.
Stock `Interface/FrameXML/TutorialFrame.lua` displays tutorial images at their natural dimensions,
so the replacement extends far outside the welcome panel and obscures its text and buttons.

`patch_tutorial_logo.py` adds explicit 256 by 128 dimensions to the Welcome page's image metadata.
The image renderer applies those dimensions and resets reused textures before loading another
page, so the logo's explicit size does not carry into later tutorial images. Artwork is unchanged.
The script preserves the source file's line endings and rejects an unexpected baseline.

```powershell
py -3 apps/client-ui-fixes/patch_tutorial_logo.py original/TutorialFrame.lua output/TutorialFrame.lua
```

Extract the effective current FrameXML file first. For this client it was supplied by
`Data/enUS/patch-enUS-3.MPQ`; no custom archive had an override. Merge the complete patched file as
`Interface/FrameXML/TutorialFrame.lua` into the verified active archive, with WoW and WarcraftXLHost
closed and a full rollback copy saved. A full client restart loads the override.

Validate with Lua 5.1 and navigate through the actual tutorial update function, including Welcome
followed by Spellbook and back, to catch stale dimensions on reused textures. In-game acceptance
still requires opening the welcome tutorial and checking its logo, text, and navigation buttons.
