# SCANNER-01 Core System & Utility Suite Documentation

This document describes the software architecture, database schemas, and field operations for the **SCANNER-01**. The suite manages sensor recordings (Ouster LiDAR and multi-ZED camera arrays) using the ROS 2 MCAP container protocol, backed by a DuckDB query pipeline.

---

# 1. System Architecture Layout

The workspace is split into two sections: the scanner functionality section and the extra utilities 

| Asset Name | Language / Type | Primary Responsibility |
| :--- | :--- | :--- |
| `Scanner.sh` | Bash Script | main function ran to activate and use the scanner as well recording data 
| `Utils.sh` | Bash Script | Tool for data integrity check, data slicing into csv files and data storage checking. |
| `query_API.py` | Python / MCAP API | called by the Scanner.sh to query recording database.
| `integrity_check.py` | Python / MCAP API | called by the Utils.sh for data integrity checking|
| `export_utility.py` | Python / ROS2 Bag | called by the Utils.sh to slice the mcap recording into csv files |
| `Recordings/` | Directory | Destination for json mcap and csv files created |

---

# 2. Scanner utility and functions

[Scanner.sh (UI Choice)]
       │
       ├───> (Option 1) ──> Record data , activates the ZED and Ouster drivers and records data for a session, use q to quit recording
       │
       ├───> (Option 2) ──> Query, queries the duckDB database for recordings based on mission ID, operator , date , etc 
       │
       └───> (Option 3) ──> Exit

---

# 3. Utilities functions

[Utils.sh (UI Choice)] 
       │
       ├───> (Option 1) ──> integrity check, checks data pack reading as well as speed.
       │
       ├───> (Option 2) ──> export utility, used to convert a recording into a csv file.
       │
       ├───> (Option 3) ──> storage utility, used to rotate storage as well as determine file size.
       │
       └───> (Option 4) ──> Exit
