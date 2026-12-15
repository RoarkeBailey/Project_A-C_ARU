import duckdb
import os

RECORDINGS_DIR = os.path.expanduser("~/ros2_ws/src/Project_A-C_ARU/scanner_recorder/Recordings")
DB_DIR = os.path.expanduser("~/ros2_ws/src/Project_A-C_ARU/data_catalog")
DB_PATH = os.path.join(DB_DIR, "recordings.db")

def main():
    os.makedirs(DB_DIR, exist_ok=True)
    con = duckdb.connect(DB_PATH)

    # 1. Ensure the central_catalog table schema exists
    con.execute("""
        CREATE TABLE IF NOT EXISTS central_catalog (
            device_serial VARCHAR,
            operator VARCHAR,
            mission_id VARCHAR,
            start_time TIMESTAMP,
            end_time TIMESTAMP,
            calibration_version VARCHAR,
            notes VARCHAR,
            mcap_path VARCHAR
        );
    """)

    # 2. Look for any existing metadata files to bootstrap the database
    json_wildcard = os.path.join(RECORDINGS_DIR, "*_meta.json")
    has_json = os.path.exists(RECORDINGS_DIR) and any(f.endswith("_meta.json") for f in os.listdir(RECORDINGS_DIR))

    if has_json:
        print("Existing metadata files found! Syncing database...")
        con.execute("DROP TABLE IF EXISTS central_catalog;")
        con.execute(f"""
            CREATE TABLE central_catalog AS 
            SELECT 
                device_serial, 
                operator, 
                mission_id, 
                CAST(start_time AS TIMESTAMP) as start_time, 
                CAST(end_time AS TIMESTAMP) as end_time, 
                calibration_version, 
                notes,
                replace(filename, '_meta.json', '.mcap') as mcap_path
            FROM read_json_auto('{json_wildcard}', filename=True);
        """)
        print("Successfully synchronized past recordings into recordings.db!")
    else:
        print("No existing metadata files found. Blank recordings.db initialized successfully!")

    # 3. Print the database contents natively (No Pandas required!)
    print("\n=== CURRENT DATABASE CATALOG ===")
    con.sql("SELECT * FROM central_catalog;").show()
    print("================================\n")
    con.close()

if __name__ == "__main__":
    main()
