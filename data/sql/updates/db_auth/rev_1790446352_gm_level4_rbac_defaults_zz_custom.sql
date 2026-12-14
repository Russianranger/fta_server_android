-- Level 4 accounts need the administrator role to inherit gameplay and command permissions.
-- Keep other default roles, realm-specific entries and explicit account denials unchanged.
DELETE FROM `rbac_default_permissions` WHERE `secId` = 4 AND `permissionId` = 192 AND `realmId` = -1;
INSERT INTO `rbac_default_permissions` (`secId`, `permissionId`, `realmId`) VALUES
(4, 192, -1);
