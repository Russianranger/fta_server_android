# mod-starter-food-water

An AzerothCore 3.3.5a module that replaces the normal starter food and water for selected classes.

## Features

- Independent configuration for every playable WotLK class.
- Up to four distinct replacement items per class.
- Strict `itemid;count` parsing and item-template existence validation.
- Replacement entries may grant any existing item type.
- Empty class settings leave the original starter inventory unchanged.
- Whole-batch inventory checks with targeted rollback for unexpected storage failures.
- No database changes.

## Configuration

Each nonempty class setting selects that class. Separate entries with commas; the semicolon separates
the item ID from its count.

```ini
[worldserver]

StarterFoodWater.Enable = 1
StarterFoodWater.Items.Warrior = "117;4"
StarterFoodWater.Items.Priest = "117;4,159;2"
StarterFoodWater.Items.Mage = "117;4,159;2"
```

Every entry must be exactly:

```text
<itemid>;<number>
```

Rules:

- A class accepts one to four distinct entries.
- A fifth entry invalidates that class setting; the original starter food/water is kept.
- Item IDs and counts must be positive decimal numbers.
- Every item ID must exist in `item_template`; replacement items may be of any item type.
- Duplicate item IDs and malformed entries invalidate that class setting.
- An empty value means the class is not selected.

Configuration reloads affect only characters whose first login has not happened yet. Characters
that have already completed their first login are never modified.

## How replacement works

AzerothCore creates normal starter supplies from the race/class/gender `CharStartOutfit` data before a
character is saved. The module runs once at first login, reads that character's live outfit definition,
and subtracts only the food/drink quantities the core normally adds for those outfit entries. It then
grants the configured replacement items, which may be of any item type. With an otherwise untouched
starter inventory, this preserves unrelated consumables and additional `playercreateinfo_item`
quantities.

The complete replacement batch is checked before any new item is stored. A failed preflight attempts
to restore the original starter supplies. If inventory changes unexpectedly after preflight, the module
attempts to remove its exact destination-slot additions and restore the originals; any failure is logged.

Inventory exposes aggregate item counts rather than creation provenance. If another login or first-login
script changes the same default item IDs before this module runs, coordinate that script's ordering or
avoid the shared IDs; the module cannot distinguish that script's items from the normal DBC quantity.

## Installation

1. Place `mod-starter-food-water` under the AzerothCore `modules/` directory.
2. Re-run CMake so AzerothCore discovers the new module and config file.
3. Build and deploy `worldserver`.
4. Copy `mod_starter_food_water.conf.dist` to `mod_starter_food_water.conf` in the server's module
   configuration directory and edit the class settings.
5. Restart `worldserver`.

No SQL import is required.

## Test checklist

1. Configure one class with one to four valid replacement entries, including a non-food item.
2. Create a character of that class and confirm the exact configured counts on first login.
3. Create an unselected-class character and confirm its starter supplies are unchanged.
4. Relog the selected character and confirm the replacement is not repeated.
5. Test exactly four entries, then a malformed entry, an unknown item ID, and five entries.
6. Test a Death Knight, multiple race/gender outfits, and a config reload before first login.
7. Confirm a same-ID replacement and custom `playercreateinfo_item` additions retain correct counts.
8. Fill the remaining starter bag slots and confirm a failed replacement restores the original items.
