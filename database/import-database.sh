#!/usr/bin/env bash
# Fresh populated seed only. This is NOT an update for an existing realm.
set -euo pipefail
umask 077

helper_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
# fta_server_android: the seed lives in AzerothCore's own layout, data/sql/base/db_auth,
# db_characters and db_world, where the servers' auto-setup and dbimport also find it.
database_root="$helper_root/../data/sql/base"
mysql_client="mysql"
mysql_server="127.0.0.1"
mysql_port="3306"
mysql_user="root"
restore_nonempty=0
validate_only=0
credential_directory=""
mysql_password=""
databases=(acore_auth acore_characters acore_world)
# The folder that holds each database's seed files.
seed_dir() {
  case "$1" in
    acore_auth) printf '%s/db_auth' "$database_root" ;;
    acore_characters) printf '%s/db_characters' "$database_root" ;;
    acore_world) printf '%s/db_world' "$database_root" ;;
  esac
}

usage() {
  cat <<'USAGE'
Usage: ./import-database.sh [options]
  --mysql PATH                  MySQL CLI executable (default: mysql in PATH)
  --host HOST                   MySQL server (default: 127.0.0.1)
  --port PORT                   TCP port (default: 3306)
  --user USER                   Import user (default: root)
  --database-root DIRECTORY     Folder containing db_auth/db_characters/db_world
                                (default: ../data/sql/base)
  --allow-restore-nonempty       DESTRUCTIVE restore of supplied tables, never a player update
  --validate-only               Check seed layout without starting MySQL
The password is prompted securely; never pass it on the command line.
USAGE
}

while (($#)); do
  case "$1" in
    --mysql|--host|--port|--user|--database-root)
      [[ $# -ge 2 ]] || { printf 'Missing value for %s\n' "$1" >&2; exit 2; }
      case "$1" in
        --mysql) mysql_client="$2" ;;
        --host) mysql_server="$2" ;;
        --port) mysql_port="$2" ;;
        --user) mysql_user="$2" ;;
        --database-root) database_root="$2" ;;
      esac
      shift 2 ;;
    --allow-restore-nonempty) restore_nonempty=1; shift ;;
    --validate-only) validate_only=1; shift ;;
    --help|-h) usage; exit 0 ;;
    *) printf 'Unknown option: %s\n' "$1" >&2; usage >&2; exit 2 ;;
  esac
done
[[ "$mysql_port" =~ ^[0-9]+$ ]] && ((mysql_port >= 1 && mysql_port <= 65535)) || {
  printf 'Invalid TCP port.\n' >&2; exit 2;
}
[[ -d "$database_root" ]] || { printf 'Missing database root: %s\n' "$database_root" >&2; exit 2; }
database_root="$(cd -- "$database_root" && pwd)"
[[ -f "$helper_root/CreateDatabases.sql" ]] || { printf 'Missing CreateDatabases.sql\n' >&2; exit 2; }
shopt -s nullglob
export LC_ALL=C
for database in "${databases[@]}"; do
  [[ -d "$(seed_dir "$database")" ]] || { printf 'Missing seed folder: %s\n' "$(seed_dir "$database")" >&2; exit 2; }
  table_files=("$(seed_dir "$database")"/table-*.sql)
  trigger_files=("$(seed_dir "$database")"/trigger-*.sql)
  ((${#table_files[@]} > 0)) || { printf 'No table files in %s\n' "$database" >&2; exit 2; }
  for sql_file in "${table_files[@]}" "${trigger_files[@]}"; do
    [[ -s "$sql_file" ]] || { printf 'Empty seed file: %s\n' "$sql_file" >&2; exit 2; }
  done
  printf '%s: %s table files, %s trigger files\n' "$database" "${#table_files[@]}" "${#trigger_files[@]}"
done
if ((validate_only)); then
  printf 'Seed layout validation passed. No MySQL process was started and nothing was imported.\n'
  exit 0
fi
command -v "$mysql_client" >/dev/null 2>&1 || { printf 'MySQL client not found: %s\n' "$mysql_client" >&2; exit 2; }

cleanup() {
  mysql_password=""
  if [[ -n "$credential_directory" && -d "$credential_directory" ]]; then
    rm -f -- "$credential_directory/client.cnf"
    rmdir -- "$credential_directory"
  fi
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
printf 'FRESH INSTALL ONLY: populated seed; existing players must use the repack update.\n'
read -r -s -p "MySQL password for $mysql_user (blank is allowed): " mysql_password </dev/tty
printf '\n' >/dev/tty

option_quote() {
  local value="$1"
  [[ "$value" != *$'\n'* && "$value" != *$'\r'* ]] || {
    printf 'MySQL option values must not contain newlines.\n' >&2; return 2;
  }
  value="${value//\\/\\\\}"
  value="${value//\"/\\\"}"
  printf '"%s"' "$value"
}
credential_directory="$(mktemp -d "${TMPDIR:-/tmp}/fta-database.XXXXXXXX")"
defaults_file="$credential_directory/client.cnf"
{
  printf '[client]\nprotocol=TCP\nhost='; option_quote "$mysql_server"
  printf '\nport=%s\nuser=' "$mysql_port"; option_quote "$mysql_user"
  printf '\npassword='; option_quote "$mysql_password"; printf '\n'
} > "$defaults_file"
mysql_password=""
client_args=("--defaults-file=$defaults_file" --no-login-paths --batch --skip-column-names
  --default-character-set=utf8mb4 --max-allowed-packet=1G)

# Preflight ALL targets before creating or replacing any table.
nonempty=()
for database in "${databases[@]}"; do
  table_count="$("$mysql_client" "${client_args[@]}" --execute="SELECT COUNT(*) FROM information_schema.tables WHERE table_schema='$database';")"
  [[ "$table_count" =~ ^[0-9]+$ ]] || { printf 'Cannot verify %s is empty; refusing import.\n' "$database" >&2; exit 2; }
  if ((table_count > 0)); then nonempty+=("$database ($table_count tables/views)"); fi
done
if ((${#nonempty[@]} > 0 && !restore_nonempty)); then
  printf 'REFUSED: existing database content: %s\n' "${nonempty[*]}" >&2
  printf 'This seed replaces table data. Use the repack update for existing players.\n' >&2
  printf 'Only an intentional destructive restore may use --allow-restore-nonempty.\n' >&2
  exit 2
fi
if ((${#nonempty[@]} > 0)); then
  printf 'DESTRUCTIVE RESTORE explicitly requested: %s\n' "${nonempty[*]}" >&2
fi
"$mysql_client" "${client_args[@]}" < "$helper_root/CreateDatabases.sql"
for database in "${databases[@]}"; do
  for sql_file in "$(seed_dir "$database")"/table-*.sql; do
    printf 'Importing %s / %s\n' "$database" "${sql_file##*/}"
    "$mysql_client" "${client_args[@]}" "--database=$database" < "$sql_file"
  done
done
for database in "${databases[@]}"; do
  for sql_file in "$(seed_dir "$database")"/trigger-*.sql; do
    printf 'Importing %s / %s\n' "$database" "${sql_file##*/}"
    "$mysql_client" "${client_args[@]}" "--database=$database" < "$sql_file"
  done
done
printf 'Database import completed. Configure compiled servers to use these databases.\n'
printf 'No authserver/worldserver or database service was started by this helper.\n'
