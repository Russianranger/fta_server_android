# Account-bound progression scrolls

Individual Progression sends a stack of 100 scrolls when a normal character advances
to a supported stage. Login also supplies the highest unlocked stage, including the
stored maximum after choosing an earlier stage, if no matching scroll remains in
that character's bags, bank or unexpired mail. A pending mail attachment prevents
another grant. Excluded accounts receive no scrolls.

There are 17 item/spell pairs: stage 1 through 18, excluding the retired stage 11.
Item entry is `811600 + stage`; spell ID is `978200 + stage`. A scroll advances the
receiving character to its stage through the existing progression setter. It never
lowers progression or changes character level. Already-unlocked stages reject use.
The normal consumable spell path consumes one scroll on a successful cast.

Each item is bound to account, stacks to 100 and cannot be sold. The effect text is
only in the spell description. Each spell uses a two-second cast and the existing
Level Up visual. Item descriptions are empty. Boss achievements are not copied
from the character that supplied the scroll.

`build_data.py` creates additive Spell and Item DBC variants from each installation's
own baseline. It preserves every pre-existing row and string. Its `sql()` helper
authors the pending world migration for item templates and the spell bindings.
The C++ mail lookup uses a prepared query against the existing character mail tables;
no character database schema change is required.

Altbots already load the offline character's saved personal XP rate. Kill and quest
XP reach that path after the world source rate, then receive the alt's dynamic level
rate and personal rate once. Reputation mirrors the configured world boost once,
including when the controlling character is at its reputation cap. No second global
multiplier should be added to these paths.

For release, rebuild worldserver with the module changes, install both DBCs on the
server, put the client DBCs in `DBFilesClient` inside existing Patch-I archives, and
deliver the pending migration under each repack's world update directory. Preserve
different customized server/client baselines and keep rollback outside live roots.

Acceptance in a fresh client session:

1. Log in a character with existing progression and no matching scroll stock. Check
   for one mail containing 100 scrolls for the highest unlocked stage.
2. Log in again with the mail pending, with a scroll in bags, and with a scroll in
   the bank. Check that no duplicate mail arrives.
3. Mail one scroll to a lower-stage character on the same account. Cast it, confirm
   the Level Up visual, one-item consumption, unchanged level and persisted stage.
4. Try another copy at the same or a later stage, and cancel a cast before it ends.
   Neither attempt should spend a scroll or change progression.
5. Exhaust the main character's matching stock and log in. Check the replacement
   stack. Also check a character that previously selected an earlier stage.
6. Summon alts with different saved personal XP rates and compare kill/quest awards.
   Check reputation awards both below and at the controlling character's cap.
