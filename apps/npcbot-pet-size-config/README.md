# NPCBot pet size settings

All 52 NPCBot pet types have an independent `NpcBot.Pet.Scale.<Type>` setting in `configs/worldserver.conf`.
The defaults preserve the sizes used by this server before configuration was added, including Silithid and Wasp
at 0.75, Chimaera at 0.67, and Raptor, Devilsaur and Rhino at 0.5. Other class and hero pets are included.

Values are absolute base model scales: 1.0 is the original model size and 0.75 is 75% of that size. The supported
range is 0.01 through 10.0; invalid or missing values use the individual pet's default. Temporary size auras still
apply and return to the configured base size when removed. Player pet scaling is unchanged.

Edit the individual setting, then run `.reload config`. Already summoned bot pets refresh on their next AI update;
new summons also use the setting. No resummon, database migration, DBC patch or client update is required.

The loose package contains the built server, source, and a `Server/configs/NPCBot_Pet_Sizes.conf.fragment` file.
Stop the server before replacing its executable. Merge the fragment into the existing `configs/worldserver.conf`;
the fragment is not loaded separately. Do not overwrite a private full configuration with a release configuration.

`maintain.py prepare` stages narrow source and config merges and records rollback data outside deployment roots.
`build` uses the existing shared build with input hashes; `publish` requires the server stopped and no players online.
`verify` checks installed hashes and unchanged pet template/model data. Build authorization is required.

`verify.py` compiles the actual configuration/native-scale/refresh methods with small host stubs, checks defaults
against the previous source and live pet models, and exercises reloads, invalid values, size aura expiry and scope.
This regression harness and a clean startup do not replace in-game visual and reload confirmation.
