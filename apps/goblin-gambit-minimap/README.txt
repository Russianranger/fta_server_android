Goblin Gambit Lockpick 5.4

The round minimap key replaces the character-frame launcher. Dinkle Minimap Dock
discovers it automatically. Left-click opens/closes Goblin Gambit; right-click
clears the loaded lock. The lockout indicator, tooltips and slash commands remain.

The addon folder contains the complete existing artwork, preserved byte for byte.
Copy addon/GoblinGambitLockpick into Interface/AddOns and /reload. A fresh addon
installation needs a client restart. No server, database or archive changes.

deploy.py verifies the inspected destinations, backs up replaced files outside
the client, and synchronizes the three maintained clients and server source copies.
Deployment receipts and the loose share folder are stored outside deployment roots:
G:/Codex_Workspace/DeploymentArtifacts/GoblinGambit_Minimap_20261011

Lua 5.1 syntax and dock integration are checked separately from rendered WoW UI.
