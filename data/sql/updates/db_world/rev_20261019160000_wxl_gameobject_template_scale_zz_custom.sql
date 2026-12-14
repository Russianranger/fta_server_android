-- Template-wide GameObject size edits have a separate audit trail from spawn transforms.
-- Existing template sizes and spawn data are unchanged by this migration.
CREATE TABLE IF NOT EXISTS `mod_warcraftxl_go_template_size_history` (
    `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    `gameobject_entry` INT UNSIGNED NOT NULL,
    `spawn_guid` INT UNSIGNED NOT NULL,
    `editor_account` INT UNSIGNED NOT NULL,
    `editor_guid` INT UNSIGNED NOT NULL,
    `action` TINYINT UNSIGNED NOT NULL COMMENT '1 apply, 2 undo, 3 failed-live-update rollback',
    `before_size` FLOAT NOT NULL,
    `after_size` FLOAT NOT NULL,
    `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    KEY `idx_entry_time` (`gameobject_entry`, `created_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
