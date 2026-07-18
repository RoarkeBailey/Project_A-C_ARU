"""
Query API for the SCANNER-01 recordings catalog (data_catalog/recordings.db).
"""

from __future__ import annotations

import argparse
import json
import os
from datetime import datetime
from typing import Optional

import duckdb

DB_PATH = os.path.expanduser("~/ros2_ws/src/Project_A-C_ARU/data_catalog/recordings.db")


def get_sessions(
    device_serial: Optional[str] = None,
    mission_id: Optional[str] = None,
    operator: Optional[str] = None,
    notes: Optional[str] = None,
    after: Optional[str] = None,
    before: Optional[str] = None,
    min_duration_minutes: Optional[float] = None,
    db_path: str = DB_PATH,
) -> list[dict]:
    if not os.path.exists(db_path):
        return []

    con = duckdb.connect(db_path, read_only=True)
    try:
        clauses = []
        params = []

        # --- Upgraded: Case-Insensitive Fuzzy Text Matching ---
        if device_serial:
            clauses.append("device_serial ILIKE ?")
            params.append(f"%{device_serial}%")
        if mission_id:
            clauses.append("mission_id ILIKE ?")
            params.append(f"%{mission_id}%")
        if operator:
            clauses.append("operator ILIKE ?")
            params.append(f"%{operator}%")
        if notes:
            clauses.append("notes ILIKE ?")
            params.append(f"%{notes}%")
            
        # --- Time & Duration Filters ---
        if after:
            clauses.append("start_time >= CAST(? AS TIMESTAMP)")
            params.append(after)
        if before:
            clauses.append("start_time <= CAST(? AS TIMESTAMP)")
            params.append(before)
        if min_duration_minutes is not None:
            clauses.append("duration_minutes >= ?")
            params.append(min_duration_minutes)

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""

        query = f"""
            WITH sessions AS (
                SELECT *,
                    ROUND(date_diff('second', start_time, end_time) / 60.0, 2) AS duration_minutes
                FROM central_catalog
            )
            SELECT * FROM sessions
            {where_sql}
            ORDER BY start_time DESC
        """

        result = con.execute(query, params)
        columns = [desc[0] for desc in result.description]
        rows = result.fetchall()
        return [dict(zip(columns, row)) for row in rows]
    finally:
        con.close()


def get_session_by_path(mcap_path: str, db_path: str = DB_PATH) -> Optional[dict]:
    # Optimization: Filter down at the database level instead of pulling everything
    filename = os.path.basename(mcap_path)
    con = duckdb.connect(db_path, read_only=True)
    try:
        result = con.execute("SELECT * FROM central_catalog WHERE mcap_path ILIKE ?", (f"%{filename}",))
        row = result.fetchone()
        if row:
            columns = [desc[0] for desc in result.description]
            return dict(zip(columns, row))
    except Exception:
        pass
    finally:
        con.close()
    return None


# ----------------------------------------------------------------------
# CLI VISUAL PRESENTATION CLEANUP
# ----------------------------------------------------------------------

def _print_table(rows: list[dict]) -> None:
    if not rows:
        print("\n[!] No matching sessions found in the catalog.")
        return

    formatted_rows = []
    for r in rows:
        formatted_rows.append({
            "device_serial": r.get("device_serial", "") or "",
            "operator": r.get("operator", "") or "",
            "mission_id": r.get("mission_id", "") or "",
            "notes": r.get("notes", "") or "",
            "mcap_file": os.path.basename(r.get("mcap_path", "")) if r.get("mcap_path") else ""
        })

    columns = list(formatted_rows[0].keys())
    widths = {c: max(len(c), max(len(str(r[c])) for r in formatted_rows)) for c in columns}

    header = " | ".join(c.ljust(widths[c]) for c in columns)
    print("\n" + header)
    print("-" * len(header))
    for r in formatted_rows:
        print(" | ".join(str(r[c]).ljust(widths[c]) for c in columns))
    print(f"\n📊 Total Results: {len(formatted_rows)} session(s)")


def _run_demo(db_path: str) -> None:
    print("=== Demo query 1: all sessions for SCANNER-01 ===")
    _print_table(get_sessions(device_serial="SCANNER-01", db_path=db_path))

    print("\n=== Demo query 2: sessions longer than 1 minute ===")
    _print_table(get_sessions(min_duration_minutes=1.0, db_path=db_path))

    print("\n=== Demo query 3: sessions starting after 2026-07-15 ===")
    _print_table(get_sessions(after="2026-07-15", db_path=db_path))


def main():
    parser = argparse.ArgumentParser(description="Query the SCANNER-01 recordings catalog")
    parser.add_argument("command", nargs="?", default="query", choices=["query", "demo"])
    parser.add_argument("--device", dest="device_serial", help="Filter by device_serial")
    parser.add_argument("--mission", dest="mission_id", help="Filter by mission_id")
    parser.add_argument("--operator", help="Filter by operator")
    parser.add_argument("--notes", help="Filter by text inside mission notes")
    parser.add_argument("--after", help="Only sessions starting at/after this date (e.g. 2026-07-15)")
    parser.add_argument("--before", help="Only sessions starting at/before this date")
    parser.add_argument(
        "--min-duration", dest="min_duration_minutes", type=float,
        help="Only sessions at least this many minutes long"
    )
    parser.add_argument("--db", dest="db_path", default=DB_PATH, help="Path to recordings.db")
    parser.add_argument("--json", action="store_true", help="Output as JSON instead of a table")

    args = parser.parse_args()

    if args.command == "demo":
        _run_demo(args.db_path)
        return

    rows = get_sessions(
        device_serial=args.device_serial,
        mission_id=args.mission_id,
        operator=args.operator,
        notes=args.notes,
        after=args.after,
        before=args.before,
        min_duration_minutes=args.min_duration_minutes,
        db_path=args.db_path,
    )

    if args.json:
        print(json.dumps(rows, indent=2, default=str))
    else:
        _print_table(rows)


if __name__ == "__main__":
    main()
