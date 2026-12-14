# ReagentBankUI

The addon is the client interface for `mod-reagent-bank-account`. It keeps the original Classic and ElvUI layouts and adds a selectable **Modern** layout.

Bundled addon version: `2.3.0-modern-scroll-snapshots`.

## Modern layout

- Open `/rbank settings` and choose **Modern** under Frame Style.
- The modern window adds a persistent category rail with stored type counts.
- Category rows use continuous mouse-wheel scrolling. The addon prefetches the next server page and keeps the classic 15-row pager unchanged in Classic and ElvUI layouts.
- Search accepts two or more characters from an item name, or an exact numeric item ID.
- The search scope button switches between all stored reagents and the most recently opened category.
- Search results are produced and paginated by the server, so results include stored items that are not on the current visible page.
- The selected layout, theme, scale, window position, and search scope remain in `ReagentBankUIDB`.

Useful commands:

- `/rbank` opens the bank.
- `/rbank style classic|elvui|modern` switches layouts.
- `/rbank search <item name or itemId>` searches from chat.
- `/rbank settings` opens visual settings.

## Installation and compatibility

Copy the `ReagentBankUI` directory into `Interface/AddOns`. Full-bank search requires the matching server module build because it adds the bounded command:

`.rbank search <page> <id|name|amount|amount_asc> <categoryId|0> <item name or ID>`

Protocol v2 adds optional marked request context to list/search commands and echoes a request ID plus storage revision in each response. Modern scrolling uses that revision as a consistent multi-page snapshot and restarts from page zero if the bank changes. The addon remains compatible with the legacy response shape; without a revision it serializes requests and rejects duplicate or drifting page boundaries instead.

Keep `ReagentBankAccount.MaxItemsPerPage` at 15 or lower. The bundled UI has 15 visible rows and the matching server now clamps larger values. Category/search payloads include their effective page size and the addon rejects oversized or incomplete replies instead of silently hiding stored items.

Reagent mutations are committed before the server publishes refreshed counts. This prevents a just-deposited item from disappearing temporarily when a synchronous list query overtakes an asynchronously queued database write.

With `AutoMigrate = 0`, changing `AccountWide` now leaves the bank unavailable until the previous mode is restored or migration is enabled. This is intentional: interpreting character GUID storage as account storage (or the reverse) can hide or cross-route items.

Classic and ElvUI layouts remain usable if Modern is not selected. There is no database migration for the layout or search feature.

The files in `Media/ModernWindow.tga`, `Media/ModernHeader.tga`, and `Media/ModernSidebar.tga` are decorative only. If they are replaced, preserve their paths; banking controls and data remain standard Lua frames layered above them.
