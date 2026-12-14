# Native repair quote fix

The customized build-12340 `Wow.exe` routes `CItem` class and subclass queries through the server-supplied
item cache, retaining an `Item.dbc` fallback. Its subclass routine clobbers EDX. The native repair-cost
caller stores the item class in EDX across that query, then uses it to select the weapon or armor cost.
The clobbered value makes the quote zero although the server can still repair the items and charge gold.
The default MerchantFrame tooltip consequently omits the repair price.

`patch_client.py` retains the custom lookup and preserves EDX around it. It redirects the short branch
at `0x707250` to an eight-byte wrapper in existing executable alignment padding at `0x7072A5`:

```asm
push edx
call 0x70728C
pop edx
ret
```

Only nine bytes change. File length, PE sections, existing client patches and repair-price formulas remain
unchanged. The script checks the caller, lookup, jump and unused padding; unfamiliar code is rejected.
It accepts an already patched input without modifying it and writes only to a new, separate output.

Stage a candidate while WoW and WarcraftXLHost are closed:

```powershell
python patch_client.py 'G:\WoW Stuff\ChromieCraft_3.3.5a\Wow.exe' 'D:\RepairStage\Wow.exe'
```

Back up each destination outside the installed folders, verify its baseline, copy the staged executable,
and read back its SHA-256. Install it at the root of each maintained client. Server executables, DBCs,
MPQs, addons, renderer binaries and launchers need no changes for this fix. Restart WoW completely.

For the native regression test, install `unicorn==2.1.4` in an isolated environment, then run:

```powershell
python test_native.py 'D:\RepairBackup\Wow.exe' `
  'F:\Desktop\Dinklepack\Data\dbc\DurabilityCosts.dbc' `
  'F:\Desktop\Dinklepack\Data\dbc\DurabilityQuality.dbc' 'D:\RepairStage\native_tests.json'
```

The fixture executes the actual x86 repair quote, per-item calculation, category detours, quality-row
accessor and rounding code. Controlled adapters provide item-cache rows, inventory objects and Lua
return collection. It reproduces zero quotes before the fix and checks weapon/armor quotes afterward,
both cache and DBC fallback paths, stack/register preservation, backpack items, item qualities and
the existing zero-cost cases. This establishes native-code behavior, not a live gameplay result.

Gameplay acceptance: open a repair merchant while gear is damaged, compare `GetRepairAllCost()` with
the anvil tooltip, then repair and confirm the money deduction and durability update. Automatic repair
can clear the quote before hovering; temporarily toggle MerchantMate repair through its settings or
`/merchantmate repair` if a manual pre-repair comparison is needed, then restore the preferred setting.
