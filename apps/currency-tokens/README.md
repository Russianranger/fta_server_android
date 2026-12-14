# Mark of the Illidari currency

Item 32897 uses CurrencyTypes record 364, the existing Burning Crusade category 23,
and visibility bit 53. That bit must remain reserved for this item. The previous
definition had category 0 and shared bit 51 with other currencies.

Apply `rev_20261009070000_mark_of_the_illidari_currency_zz_custom.sql` from
`data/sql/updates/pending_db_world`. It changes only this item's classification,
currency bag-family flag and stack limit, and adds matching database DBC overrides.
It preserves item quantities, prices, loot, vendor requirements and other item fields.

Run these commands against each destination's latest DBCs, using separate output files:

```powershell
python apps/currency-tokens/mark_illidari.py CurrencyTypes INPUT/CurrencyTypes.dbc OUTPUT/CurrencyTypes.dbc
python apps/currency-tokens/mark_illidari.py Item INPUT/Item.dbc OUTPUT/Item.dbc
```

The authoring tool rejects record/visibility-bit collisions and verifies that all
unrelated records and the string block remain unchanged. Install the resulting
files as `DBFilesClient\CurrencyTypes.dbc` and `DBFilesClient\Item.dbc` in **Patch-I.mpq**,
and in each server's `Data/dbc` folder. Preserve each copy's unrelated custom rows.
Do not replace a complete archive with another client's archive.

Restart the server and fully restart WoW after deployment; `/reload` cannot reload DBCs.
If item 32897 is cached, invalidate its old item-query cache record with WoW closed
so the client fetches the new classification and stack limit. Preserve unrelated records.
Check Mark of the Illidari in the Currency tab under Burning Crusade, acquire another
Mark, verify its count and icon, spend Marks at an existing vendor, and confirm that
other currencies retain their counts. Existing bag/bank/mail item locations are retained;
verify existing held stacks after relogging.
