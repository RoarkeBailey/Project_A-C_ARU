#!/usr/bin/env bash
# =======================================================================
# SCANNER-01 UTILITIES (MINIMALIST HANDHELD EDITION)
# =======================================================================

set -uo pipefail

# --- Absolute Path Configuration ---
SCAN_DIR="$HOME/ros2_ws/src/Project_A-C_ARU/scanner_recorder/Recordings"
UTILS_DIR="$HOME/ros2_ws/src/Project_A-C_ARU/scanner_recorder/scanner_recorder/utils"

INTEGRITY_SCRIPT="$UTILS_DIR/integrity_check.py"
EXPORT_SCRIPT="$UTILS_DIR/export_utility.py"

# --- Visual UI Color Codes ---
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
NC='\033[0m' # No Color

# -----------------------------------------------------------------------
# HELPER: AUTOMATED MCAP FILE PICKER
# -----------------------------------------------------------------------
select_mcap_file() {
    shopt -s nullglob
    local files=( "$SCAN_DIR"/*.mcap )
    shopt -u nullglob

    if [ ${#files[@]} -eq 0 ]; then
        echo -e "${RED}❌ No MCAP files found in directory: $SCAN_DIR${NC}"
        SELECTED_FILE=""
        return 1
    fi

    echo -e "${YELLOW}Available recordings:${NC}"
    for i in "${!files[@]}"; do
        echo -e " $((i+1))) $(basename "${files[i]}")"
    done
    echo -e " $(( ${#files[@]} + 1 ))) Go Back"
    echo "----------------------------------------"

    while true; do
        read -r -p "Select file number (1-$(( ${#files[@]} + 1 ))): " choice

        if [[ "$choice" =~ ^[0-9]+$ ]]; then
            if [[ "$choice" -eq $(( ${#files[@]} + 1 )) ]]; then
                SELECTED_FILE=""
                return 1
            elif [[ "$choice" -ge 1 && "$choice" -le ${#files[@]} ]]; then
                SELECTED_FILE="${files[$((choice-1))]}"
                return 0
            fi
        fi
        echo -e "${RED}❌ Invalid selection. Please enter a number on the list.${NC}"
    done
}

# -----------------------------------------------------------------------
# OPTION 1: DATA INTEGRITY CHECKER
# -----------------------------------------------------------------------
run_integrity_checker() {
    clear
    echo -e "${BLUE}--- DATA INTEGRITY CHECKER ---${NC}"

    if ! select_mcap_file; then
        return
    fi

    echo ""
    echo -e "${CYAN}Running integrity checks on: $(basename "$SELECTED_FILE")...${NC}"
    echo "----------------------------------------"

    python3 "$INTEGRITY_SCRIPT" --file "$SELECTED_FILE"

    if [ $? -eq 0 ]; then
        echo -e "\n${GREEN}✓ Integrity Check processing completed.${NC}"
    else
        echo -e "\n${RED}❌ Integrity Check reported an error/failure.${NC}"
    fi
}

# -----------------------------------------------------------------------
# OPTION 2: DATA EXPORT UTILITY
# -----------------------------------------------------------------------
run_export_utility() {
    clear
    echo -e "${BLUE}--- MCAP DATA EXPORTER ---${NC}"

    if ! select_mcap_file; then
        return
    fi

    # 1. Prompt for the Target Sensor Topic
    echo -e "\n${YELLOW}Select a sensor stream to extract to CSV:${NC}"
    echo " 1) Ouster LiDAR IMU (/ouster/imu)"
    echo " 2) ZED Front Camera IMU (/zed_multi/zed_front/imu/data)"
    echo " 3) Custom Topic (Type manually)"
    read -r -p "Select an option [1-3]: " topic_choice

    local EXPORT_TOPIC=""
    case "$topic_choice" in
        1) EXPORT_TOPIC="/ouster/imu" ;;
        2) EXPORT_TOPIC="/zed_multi/zed_front/imu/data" ;;
        3)
            echo ""
            read -r -p "Enter the full ROS 2 topic path: " custom_topic
            EXPORT_TOPIC="$custom_topic"
            ;;
        *)
            EXPORT_TOPIC="/ouster/imu"
            echo -e "${YELLOW}Invalid choice. Defaulting to /ouster/imu${NC}"
            sleep 1
            ;;
    esac

    if [[ -z "$EXPORT_TOPIC" ]]; then
        echo -e "\n${RED}❌ Error: Topic path cannot be empty. Export aborted.${NC}"
        return
    fi

    # 2. Automatically generate a clean, descriptive output path
    local FILE_BASENAME=$(basename "$SELECTED_FILE" .mcap)
    local SAFE_TOPIC_NAME=$(echo "$EXPORT_TOPIC" | sed 's/^\///; s/\//_/g')
    local DEFAULT_OUTPUT="${FILE_BASENAME}_${SAFE_TOPIC_NAME}.csv"

    echo -e "\n${YELLOW}Output Configuration:${NC}"
    echo "Default directory locked to: Recordings/"
    read -r -p "Enter filename [ENTER for default: $DEFAULT_OUTPUT]: " user_output

    local EXPORT_OUTPUT=""
    if [[ -z "$user_output" ]]; then
        EXPORT_OUTPUT="$SCAN_DIR/$DEFAULT_OUTPUT"
    else
        if [[ "$user_output" != *.csv ]]; then
            user_output="${user_output}.csv"
        fi
        EXPORT_OUTPUT="$SCAN_DIR/$user_output"
    fi

    # 3. Execute the command with all required parameters
    echo ""
    echo -e "${CYAN}Extracting data stream...${NC}"
    echo " File:   $(basename "$SELECTED_FILE")"
    echo " Topic:  $EXPORT_TOPIC"
    echo " Output: $(basename "$EXPORT_OUTPUT")"
    echo "----------------------------------------"

    python3 "$EXPORT_SCRIPT" csv --input "$SELECTED_FILE" --topic "$EXPORT_TOPIC" --output "$EXPORT_OUTPUT"

    # 4. Handle exit codes and inspect the folder content visually
    if [ $? -eq 0 ]; then
        echo -e "\n${GREEN}✓ Export task completed successfully!${NC}"
        echo -e "Location: $EXPORT_OUTPUT"

        echo -e "\n${YELLOW}Current CSV Catalog:${NC}"
        echo "----------------------------------------"

        shopt -s nullglob
        local csv_files=( "$SCAN_DIR"/*.csv )
        shopt -u nullglob

        if [ ${#csv_files[@]} -eq 0 ]; then
            echo -e "${RED}[!] No CSV files detected.${NC}"
        else
            for csv in "${csv_files[@]}"; do
                if [[ "$csv" == "$EXPORT_OUTPUT" ]]; then
                    echo -e " ${GREEN}✓ $(basename "$csv") (New)${NC}"
                else
                    echo "   $(basename "$csv")"
                fi
            done
        fi
        echo "----------------------------------------"
    else
        echo -e "\n${RED}❌ Export script encountered an error.${NC}"
    fi
}

# -----------------------------------------------------------------------
# OPTION 3: STORAGE MANAGER & FILE ROTATION
# -----------------------------------------------------------------------
run_storage_rotation() {
    clear
    echo -e "${BLUE}--- STORAGE HEALTH & ROTATION ---${NC}"
    
    echo -e "${YELLOW}System Partition Status:${NC}"
    df -h / | awk 'NR==1 || NR==2 {print "  " $0}'
    echo "----------------------------------------"
    
    local folder_size
    folder_size=$(du -sh "$SCAN_DIR" 2>/dev/null | awk '{print $1}')
    echo -e "Recordings Size: ${CYAN}$folder_size${NC}"
    echo "----------------------------------------"
    
    echo "Select action:"
    echo " 1) View files sorted by age (Oldest first)"
    echo " 2) Rotate out logs older than X days"
    echo " 3) Go Back"
    read -r -p "Option [1-3]: " rot_choice

    case "$rot_choice" in
        1)
            echo -e "\n${CYAN}Files by age (Oldest first):${NC}"
            # FIXED: -printf '%F %TR  %f\n' pulls YYYY-MM-DD HH:MM and just the file name
            find "$SCAN_DIR" -type f -printf '%TY-%Tm-%Td %TH:%TM  %f\n' 2>/dev/null | sort | awk '{print "  " $0}'
            ;;
        2)
            echo ""
            read -r -p "Delete records older than how many days?: " days_limit
            if [[ ! "$days_limit" =~ ^[0-9]+$ ]]; then
                echo -e "${RED}❌ Error: Invalid number of days.${NC}"
                return
            fi
            
            echo -e "\n${RED}❌ WARNING: The following files will be permanently deleted:${NC}"
            # FIXED: Cleaned up the path strings here too for consistent visual layout
            find "$SCAN_DIR" -type f -mtime +"$days_limit" \( -name "*.mcap" -o -name "*.json" -o -name "*.csv" \) -printf '  %F %TR  %f\n'
            
            echo ""
            read -r -p "Proceed with deletion? (y/N): " confirm
            if [[ "$confirm" =~ ^[yY](es)?$ ]]; then
                find "$SCAN_DIR" -type f -mtime +"$days_limit" \( -name "*.mcap" -o -name "*.json" -o -name "*.csv" \) -exec rm -f {} \;
                echo -e "${GREEN}✓ Cleanup complete. Space reclaimed.${NC}"
            else
                echo -e "${YELLOW}Aborted. No data deleted.${NC}"
            fi
            ;;
        *)
            return
            ;;
    esac
}

# =======================================================================
# MAIN CONTROL INTERFACE LOOP
# =======================================================================
while true; do
    clear
    echo -e "${CYAN}=== SYSTEM UTILITY PANEL ===${NC}"
    echo -e "1) Run Data Integrity Checker"
    echo -e "2) Export MCAP Data (to CSV)"
    echo -e "3) Disk Cleanup & File Rotation"
    echo -e "4) ❌ Exit Utilities"
    echo -e "${CYAN}============================${NC}"
    read -r -p "Select an option (1-4): " SYSTEM_MODE

    case "$SYSTEM_MODE" in
        1)
            run_integrity_checker
            echo -ne "\nPress [ENTER] to return to the utilities menu..."
            read -r
            ;;
        2)
            run_export_utility
            echo -ne "\nPress [ENTER] to return to the utilities menu..."
            read -r
            ;;
        3)
            run_storage_rotation
            echo -ne "\nPress [ENTER] to return to the utilities menu..."
            read -r
            ;;
        4)
            echo -e "\n${CYAN}Closing utilities panel. Goodbye :) ${NC}"
            exit 0
            ;;
        *)
            echo -e "\n${RED}❌ Invalid selection. Please try again.${NC}"
            sleep 2
            ;;
    esac
done
