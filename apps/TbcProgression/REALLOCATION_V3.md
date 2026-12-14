# TBC all-chunk reallocation

This is a replacement SQL allocation against the installed earlier TBC package, not another blanket percentage
bonus. It reviews 3,534 source-verified items and changes 871 of them. It includes 46 of the 123 reviewed trinkets.
Every ID, before/after stat, retained item, and exception is recorded in the delivered manifest and `ALL_ITEMS.md`.

The SQL has not been imported into persistent tables. SQL integration tests use session-local copies of the
world's `item_template` table. Restart worldserver after importing the combined migration; no C++ build is needed.
The enabled pending migration can also be applied by the server's database updater, depending on configuration.

## Allocation rules

- Ordinary sockets always receive eight allocation units; metas always receive twelve. The allowances stay fixed
  throughout TBC. Gem quality, socket bonuses, color matching, meta activation, and meta effects are excluded.
- Physical allocation units are one per Strength/Agility/general secondary rating and half per AP/RAP. Spell power
  costs 8/9 of a unit. Healer Intellect/Spirit consume half a unit and MP5 consumes two units, while remaining fixed.
  These are explicit design weights, not Blizzard's item-budget formula or simulated damage/healing.
- Each of the 15 offensive tier families uses median slot shares derived from its cleaned pre-rebalance baseline.
  T4 and T6 begin with their installed total allocations. The T5 target is the geometric midpoint of each slot's
  endpoints. Primary-stat allocation is fitted separately, including the same ordinary socket allowance.
- A role-qualified, actually wearable Naxx reference can establish a T4 power-comparison floor. Defensive items
  cannot become DPS benchmarks; caster items cannot borrow healer set references. A missing reference is reported
  rather than replaced with an inappropriate one. The check uses the previous documented role weights as a second
  diagnostic, not as proof of encounter DPS. Four weak T4 pieces required targeted floor corrections; their T5
  midpoints are fitted again while the T6 upper targets stay unchanged.
- Secondary ratings retain their native types. A rating cannot exceed `CEIL(1.10 * MAX(existing, baseline))`.
  The remaining allocation uses the existing primary pool within explicit native/current primary caps. No cap
  permits extra budget above the fitted item target. Final ceilings are enforced after all distribution and
  rounding, with at most half one allocation unit of rounding tolerance.
- Non-set armor/accessories retain their identity and receive the matching family correction. Large within-stage,
  same-role/slot/armor/quality outliers are trimmed using peer distributions, with a maximum 15% budget reduction
  from that outlier rule. Low-offense gear is not automatically compensated for unpriced stamina or utility.
- Complete, unambiguous S1–S4 PvP item families use their own fixed S1/S4 endpoints and geometric middle seasons.
  Resilience stays unchanged; PvP does not receive a PvE allocation in addition to its resilience budget.
- Weapons and trinkets with native baseline stats receive the matching role's baseline-to-target adjustment,
  capped at 15% before integer rounding. Rating caps still apply. Weapon damage/speed and proc/use effects remain
  unchanged. A trinket without a usable native baseline gets no invented stats or proc-to-permanent conversion.
- Existing small tank Stamina increases are retained, including feral pieces. No second Stamina increase is stacked.
  Mixed-role gear without a justified specialization change is retained. Those are completed review chunks with
  no additional SQL updates, not omitted groups.
- Sunwell T6 extensions are compared with their own slot peers; they are never added to the five-piece T6 totals.
  The reviewed legendaries, including Felo'melorn 420794 at 327 spell power, remain unchanged.

Only raw stat slots change. Armor, sockets, item levels, qualities, restrictions, effects, display data, sets,
Stamina, and weapon damage/speed remain intact. Existing Vanilla/SoD/Naxx items and Corrupted Ashbringer are protected.
The earlier eight duplicate-stat/haste-weapon corrections are preserved.

## Chunks

| Chunk | Reviewed | Changed |
|---|---:|---:|
| Warrior DPS sets, including separately reviewed Sunwell extensions | 18 | 15 |
| Other physical armor/accessories | 612 | 154 |
| Caster armor/accessories | 534 | 146 |
| Healing armor/accessories | 353 | 98 |
| Tank armor/shields | 221 | 0 |
| Weapons/trinkets/relics | 481 | 279 |
| PvP | 1,080 | 179 |
| Mixed/situational items | 235 | 0 |

The combined migration is the default. Individual chunks are optional review/deployment units and have disjoint
IDs. Applying all chunks is tested to produce exactly the same rows as the combined migration. Applying the
combined file afterward is a no-op. Tank and mixed-role chunk files contain comments only.

Implemented customs changed: **63808, 828042, 829383, 830729, 910001**. The other reviewed customs are listed with
their reasons for retention in `custom_review_final.json`. The outlier review explicitly includes large relative
changes, such as correcting the S2 Endgame/Reprieve spell-power jump within their S1–S4 progression.

For warrior DPS, five-piece Strength changes from the installed **225 / 238 / 298** to **229 / 260 / 310**.
The new allocation totals rise **16.89%** from T4 to T5 and **16.92%** from T5 to T6; these are budget gains,
not damage percentages. All 150 same-slot adjacent-tier allocation comparisons increase; their gains range
from 12.98% to 23.19%, within the enforced 8–25% bounds.

## Import and rollback

1. Back up `item_template` and use the combined `rev_1789946531_tbc_all_chunks_reallocation_zz_custom.sql`.
2. Execute the whole script in one connection against the world database. It accepts only the captured before
   state or its exact after state. Any missing or drifted item aborts the whole batch before persistent updates.
3. Run the verification companion. Zero rows means all 871 expected items match.
4. Restart worldserver and inspect representative item tooltips/equipped stats. Existing item-cache behavior and
   player/NPCBot combat still require in-game validation.

Use the complete rollback companion to restore the exact pre-v3 rows, including all already-installed earlier
changes. Repository rollback, verification, and individual chunk files end in `.sql.disabled` so the updater does
not execute them automatically. The delivery archive supplies manually runnable `.sql` copies in separate folders.

The previous combined migration `rev_1789938000_tbc_equipment_progression_zz_custom.sql` is superseded. Its full-row
guards reject the new v3 rows, and it was not recorded in the live `updates` table despite its data being installed.
Its original contents are retained under `manual_rollback` with a `.sql.disabled` suffix, avoiding an incompatible
automatic replay after a manual v3 import. Do not rerun the old combined package after importing v3.

## Validation and limits

The static audit checks complete prior-candidate coverage, unique ownership, native stat identities, general rating
types, no duplicate stats, all final ceilings, unchanged non-stat fields, preserved Stamina, the Naxx reference
filters/floors, and all 150 adjacent-tier allocation comparisons. It also supplies a complete trinket/custom report.
Warrior and paladin tank tier armor and Stamina totals were checked for progression and retained unchanged.

The MySQL test applies all changes on a full temporary copy, verifies affected and unaffected rows, repeats the
apply, restores the exact baseline, repeats rollback, and injects missing/drifted/mixed-state failures. A client
that continues after errors still cannot partly apply a guarded batch. Individual chunks are tested separately
against the combined result. Production fingerprints are checked afterward to confirm persistent rows were unchanged.

Set-bonus effects, proc uptime, talents, rotations, encounter behavior, and NPCBot valuation are not simulated.
Existing effects remain intact. This is a controlled allocation repair with explicit constraints; database tests
and comparison budgets do not establish a measured DPS/healing gain or guarantee every individual swap is optimal.

The repository-wide C++ linter remains red with output identical to the pre-existing baseline; no C++ was edited.
The SQL linter also reports existing issues and misidentifies built-in functions/multiline statements in these
guarded scripts. Scoped checks found only those known parser diagnostics. Actual MySQL execution, guard, and
rollback tests pass; no linter success is claimed.

## Reproducing the package

The frozen input directory is the task's `sod-equipment/tbc_progression/implementation_v3` artifact directory.
The prior cleaned baseline is the neighboring `implementation` directory. Raw captures remain outside Git and
outside the delivery archive; they include the complete custom server item/source data needed for regeneration.
No database credentials are stored in the package.

```text
python apps/TbcProgression/reallocate.py <v3-snapshot> <previous-snapshot>
python apps/TbcProgression/audit_reallocation.py <v3-snapshot> <previous-snapshot>
python apps/TbcProgression/package_reallocation.py <v3-snapshot> <private-capture-helper> \
    data/sql/updates/pending_db_world --revision 1789946531
```

The first two commands are offline. The third reads the live baseline and writes only temporary database tables
for its tests. It generates the guarded SQL files; it does not deploy their changes to persistent tables.
