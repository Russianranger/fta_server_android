"""Run the repository's unmodified checks on the owned changes only."""
from pathlib import Path
import ast
import contextlib
import io
import json
from audit import ROOT, save, sha

REPO = Path(__file__).resolve().parents[2]


def definitions(path):
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    # These legacy command-line linters execute a whole-repository scan on import.
    # Load their exact function definitions without running their module-level driver.
    tree.body = [node for node in tree.body if not isinstance(node, ast.Expr)
                 and not (isinstance(node, ast.Assign) and any(
                     isinstance(t, ast.Name) and t.id == "all_files" for t in node.targets))]
    namespace = {"__file__": str(path)}
    exec(compile(tree, str(path), "exec"), namespace)
    return namespace


def main():
    report = {}
    cpp_paths = [REPO / "src/server/scripts/Custom/Custom_Spell_Scripts/dk_tier6_sets.cpp",
                 REPO / "src/server/scripts/Custom/custom_script_loader.cpp"]
    sql_path = REPO / "data/sql/updates/pending_db_world/rev_20261009080000_dk_tier6_gravebound_zz_custom.sql"
    for language, paths in (("cpp", cpp_paths), ("sql", [sql_path])):
        check = definitions(REPO / f"apps/codestyle/codestyle-{language}.py")
        names = (["multiple_blank_lines_check", "trailing_whitespace_check", "get_counter_check",
                  "misc_codestyle_check", "get_typeid_check", "npcflags_helpers_check", "itemflag_helpers_check",
                  "itemtemplateflag_helpers_check", "qualifier_alignment_check"] if language == "cpp" else
                 ["multiple_blank_lines_check", "trailing_whitespace_check", "sql_check", "insert_delete_safety_check",
                  "semicolon_check", "backtick_check", "non_innodb_engine_check"])
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            for path in paths:
                with path.open(encoding="utf-8") as source:
                    for name in names:
                        check[name](source, str(path))
        report[language] = dict(results=check["results"], failed=check["error_handler"],
            output=output.getvalue(), files={str(p): sha(p.read_bytes()) for p in paths})
    save("Review/Lint.json", report)
    print(json.dumps(report, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
