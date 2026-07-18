#!/usr/bin/env bash
# =======================================================================
# Combined Launcher & Database Query Tool for SCANNER-01 (Field UI Edition)
# =======================================================================

set -uo pipefail

# --- Core System Variables (Preserved) ---
WS_ROOT="$HOME/ros2_ws"
WORKSPACE_SETUP="$WS_ROOT/install/setup.bash"
REPO_DIR="$WS_ROOT/src/Project_A-C_ARU"
QUERY_SCRIPT="$REPO_DIR/data_catalog/query_API.py"

# --- Visual UI Color Codes ---
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
NC='\033[0m' # No Color

# -----------------------------------------------------------------------
# MODE 2: DATABASE QUERY WIZARD FUNCTION
# -----------------------------------------------------------------------
run_database_wizard() {
    clear
    echo -e "${BLUE}========================================${NC}"
    echo -e "${BLUE}         DATABASE QUERY WIZARD          ${NC}"
    echo -e "${BLUE}========================================${NC}"
    echo "Fill out the fields below to search the catalog."
    echo "Press [ENTER] on any field to skip it and omit it from the search."
    echo "----------------------------------------------------------------"

    read -r -p "What are you looking for -> Operator Name (e.g., Roarke): " Q_OPERATOR
    read -r -p "What are you looking for -> Mission ID (e.g., field-test-2): " Q_MISSION
    read -r -p "What are you looking for -> Text in Notes (e.g., fail): " Q_NOTES
    
    while true; do
        read -r -p "What are you looking for -> Date (Format: YYYY-MM-DD): " Q_DATE
        if [[ -z "$Q_DATE" ]]; then
            break 
        elif [[ "$Q_DATE" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}$ ]]; then
            break 
        else
            echo -e "${RED}❌ Error: Invalid date format. Please use YYYY-MM-DD or press Enter to skip.${NC}"
        fi
    done

    if [[ -z "$Q_OPERATOR" && -z "$Q_MISSION" && -z "$Q_DATE" && -z "$Q_NOTES" ]]; then
        echo ""
        echo -e "${RED}❌ No query selected.${NC}"
        return
    fi

    CMD=("python3" "$QUERY_SCRIPT" "query")
    if [[ -n "$Q_OPERATOR" ]]; then CMD+=("--operator" "$Q_OPERATOR"); fi
    if [[ -n "$Q_MISSION" ]]; then CMD+=("--mission" "$Q_MISSION"); fi
    if [[ -n "$Q_NOTES" ]]; then CMD+=("--notes" "$Q_NOTES"); fi
    if [[ -n "$Q_DATE" ]]; then CMD+=("--after" "$Q_DATE"); fi

    echo ""
    echo -e "${CYAN}🔍 Executing database query...${NC}"
    "${CMD[@]}"
}

# -----------------------------------------------------------------------
# MODE 1: RECORD DATA FUNCTION
# -----------------------------------------------------------------------
run_record_data() {
    clear
    echo -e "${RED}========================================${NC}"
    echo -e "${RED}          LIVE DATA RECORDING           ${NC}"
    echo -e "${RED}========================================${NC}"

    if [ ! -f "$WORKSPACE_SETUP" ]; then
        echo ""
        echo -e "${YELLOW}[run_scanner] 🛠️  Workspace setup files missing at $WORKSPACE_SETUP${NC}"
        echo -e "${YELLOW}[run_scanner] Building environment dynamically via colcon build...${NC}"
        echo "----------------------------------------------------------------"
        
        if [ -d "$WS_ROOT" ]; then
            if (cd "$WS_ROOT" && colcon build); then
                echo "----------------------------------------------------------------"
                echo -e "${GREEN}[run_scanner] 🎉 Environment built successfully!${NC}"
            else
                echo "----------------------------------------------------------------"
                echo -e "${RED}[run_scanner] ❌ ERROR: Dynamic build failed.${NC}" >&2
                return
            fi
        else
            echo -e "${RED}[run_scanner] ❌ ERROR: Workspace directory $WS_ROOT does not exist.${NC}" >&2
            return
        fi
    fi

    set +u
    source "$WORKSPACE_SETUP"
    set -u 

    DEFAULT_OP="ARU_Official"
    DEFAULT_MS="Mission_$(date +%Y-%m-%d)"
    DEFAULT_MSG="Standard recording"

    if [[ -z "${OPERATOR_NAME:-}" ]]; then
        read -r -p "Enter Operator Name for this mission [$DEFAULT_OP]: " IN_OPERATOR
        export OPERATOR_NAME="${IN_OPERATOR:-$DEFAULT_OP}"
    else
        export OPERATOR_NAME
    fi

    if [[ -z "${MISSION_ID:-}" ]]; then
        read -r -p "Enter Mission ID for this mission [$DEFAULT_MS]: " IN_MISSION
        export MISSION_ID="${IN_MISSION:-$DEFAULT_MS}"
    else
        export MISSION_ID
    fi

    if [[ -z "${MISSION_NOTES:-}" ]]; then
        read -r -p "Enter Notes for this mission [$DEFAULT_MSG]: " IN_NOTES
        # FIX: Changed IN_MISSION to IN_NOTES, and target to MISSION_NOTES
        export MISSION_NOTES="${IN_NOTES:-$DEFAULT_MSG}"
    else
        export MISSION_NOTES
    fi

    PIDS=()

    cleanup() {
        echo ""
        echo -e "${YELLOW}[run_scanner] Shutting down sensor drivers and recorder nodes...${NC}"
        echo -e "${YELLOW}[run_scanner] Sending graceful stop signal to ROS 2 nodes...${NC}"
        
        pkill -INT -f recorder_node 2>/dev/null
        pkill -INT -f ouster_ros 2>/dev/null
        pkill -INT -f zed_wrapper 2>/dev/null
        
        for pid in "${PIDS[@]}"; do
            if kill -0 "$pid" 2>/dev/null; then
                kill -INT "$pid" 2>/dev/null
            fi
        done
        
        echo -n "[run_scanner] Polling processes to finish saving metadata & updating DuckDB"
        for i in {1..5}; do
            still_alive=0
            if pgrep -f recorder_node >/dev/null || pgrep -f ouster_ros >/dev/null || pgrep -f zed_wrapper >/dev/null; then
                still_alive=1
            fi
            if [ "$still_alive" -eq 0 ]; then
                break
            fi
            sleep 1
            echo -n "."
        done
        echo ""

        if pgrep -f recorder_node >/dev/null; then
            echo -e "${RED}[run_scanner] ⚠️  Node did not exit cleanly. Force terminating...${NC}"
            pkill -9 -f recorder_node 2>/dev/null
        fi
        
        for pid in "${PIDS[@]}"; do
            if kill -0 "$pid" 2>/dev/null; then
                kill -9 "$pid" 2>/dev/null
            fi
        done
        
        wait 2>/dev/null
        
        echo -e "${GREEN}[run_scanner] All background processes stopped and database updated successfully.${NC}"
        
        echo ""
        echo -e "${GREEN}========================================${NC}"
        echo -e "${GREEN}      RECORDING SESSION SUMMARY         ${NC}"
        echo -e "${GREEN}========================================${NC}"
        echo -e "👤 Operator:   $OPERATOR_NAME"
        echo -e "🚀 Mission ID:  $MISSION_ID"
        echo -e "📅 Date:        $(date +%Y-%m-%d)"
        echo -e "📝 Notes:       ${MISSION_NOTES:-None}"
        echo -e "${GREEN}========================================${NC}"
        echo ""
    }

    # Set up trap specifically for this runtime session
    trap cleanup EXIT INT TERM

    echo "----------------------------------------------------------------"
    echo "[run_scanner] Starting Ouster driver... (placeholder)"
    echo "[run_scanner] Starting ZED driver(s)... (placeholder)"

    sleep 5

    echo "[run_scanner] Starting ROS 2 recorder node..."
    ros2 run scanner_recorder recorder_node \
        --ros-args \
        -p operator:="$OPERATOR_NAME" \
        -p mission_id:="$MISSION_ID" \
        -p notes:="$MISSION_NOTES" &
    PIDS+=($!)

    echo "----------------------------------------------------------------"
    echo -e "${GREEN}[run_scanner] 🟢 SYSTEM ACTIVE & RECORDING DATA.${NC}"
    echo -e "Operator: $OPERATOR_NAME | Mission: $MISSION_ID"
    echo -e "${YELLOW}[run_scanner] Press [q] at any time to stop scanners and save.${NC}"
    echo "----------------------------------------------------------------"

    while true; do
        if read -r -s -n 1 -t 1 key; then
            if [[ "$key" == "q" || "$key" == "Q" ]]; then
                echo ""
                echo -e "${YELLOW}[run_scanner] 'q' key detected. Initiating teardown sequence...${NC}"
                break
            fi
        fi
        
        if ! pgrep -f recorder_node >/dev/null; then
            echo -e "${RED}[run_scanner] WARNING: Recorder node stopped unexpectedly.${NC}"
            break
        fi
    done

    # Execute cleanup manually upon clean 'q' exit, then remove traps to return to menu safely
    cleanup
    trap - EXIT INT TERM
}

# =======================================================================
# MAIN CONTROL INTERFACE LOOP
# =======================================================================
while true; do
    clear
    echo -e "${CYAN}========================================${NC}"
    echo -e "${CYAN}    SCANNER-01 SYSTEM CONTROL PANEL     ${NC}"
    echo -e "${CYAN}========================================${NC}"
    echo -e "1) 🔴 Record Data (Run Sensors & Recorder)"
    echo -e "2) 🔍 Query the Central Catalog Database"
    echo -e "3) ❌ Exit Control Panel"
    echo -e "${CYAN}========================================${NC}"
    read -r -p "Select an option (1, 2, or 3): " SYSTEM_MODE

    case "$SYSTEM_MODE" in
        1)
            run_record_data
            echo -ne "\nPress [ENTER] to return to the main menu..."
            read -r
            ;;
        2)
            run_database_wizard
            echo -ne "\nPress [ENTER] to return to the main menu..."
            read -r
            ;;
        3)
            echo -e "\n${CYAN}👋 Shutting down Control Panel interface. Safe scanning!${NC}"
            exit 0
            ;;
        *)
            echo -e "\n${RED}❌ Invalid selection. Please try again.${NC}"
            sleep 2
            ;;
    esac
done
