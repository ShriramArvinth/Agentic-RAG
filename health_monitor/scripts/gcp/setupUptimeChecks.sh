#!/bin/bash

###########################################
# GCP Uptime Checks Setup for Health Monitor
# Adapted for iCliniq RAG Health Monitor Service
###########################################

if [ "$#" -ne 5 ]; then
    echo "Usage: $0 <project_id> <SERVICE_NAME> <REGION> <emails> <service_url>"
    echo "Example: $0 my-project health-monitor us-central1 admin@icliniq.com,ops@icliniq.com https://health-monitor.example.com"
    exit 1
fi

GCP_PROJECT_ID="$1"
SERVICE_NAME="$2"
REGION="$3"
# Parse emails as comma-separated list
IFS=',' read -r -a emails <<< "$4"
SERVICE_URL="$5"

# Configuration
channel_ids=()

# Fix path resolution for health monitor
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" &> /dev/null && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/../../" &> /dev/null && pwd)"
CONFIG_DIR="$PROJECT_ROOT/src/shared/config"

# Verify config directory exists
if [ ! -d "$CONFIG_DIR" ]; then
    echo "Error: Config directory not found: $CONFIG_DIR"
    echo "Expected: $CONFIG_DIR"
    exit 1
fi

# Health monitor specific config files
json_files=("$CONFIG_DIR/health.config.json" "$CONFIG_DIR/fitness.config.json")

###########################################
# Notification Channel Management
###########################################

create_notification_channels() {
    echo "Creating notification channels..."
    existing_channels=$(gcloud alpha monitoring channels list --project="$GCP_PROJECT_ID" --format="json")

    for email in "${emails[@]}"
    do
        echo "Checking notification channel for $email..."
        channel_id=$(echo "$existing_channels" | jq -r --arg email "$email" '.[] | select(.type=="email" and .labels.email_address==$email) | .name')

        if [ -z "$channel_id" ]; then
            echo "Creating notification channel for $email..."
            channel_content=$(cat <<EOF
{
  "type": "email",
  "displayName": "$email",
  "labels": {
    "email_address": "$email"
  }
}
EOF
)
            channel_file=$(mktemp)
            echo "$channel_content" > "$channel_file"
            channel_id=$(gcloud alpha monitoring channels create --channel-content-from-file="$channel_file" --project="$GCP_PROJECT_ID" --format="value(name)")
            rm "$channel_file"
        else
            echo "Notification channel for $email already exists."
        fi

        channel_ids+=("$channel_id")
    done
}

###########################################
# Uptime Check and Alert Policy Management
###########################################

create_alert_policy() {
    local name=$1
    local check_id=$2

    echo "Creating alert policy for check_id: $check_id"
    local channels_json=$(printf ', "%s"' "${channel_ids[@]}")
    channels_json="[${channels_json:2}]"

    local policy_json=$(cat <<EOF
{
    "displayName": "$name",
    "conditions": [{
        "displayName": "$name Condition",
        "conditionThreshold": {
            "filter": "resource.type = \"uptime_url\" AND metric.type = \"monitoring.googleapis.com/uptime_check/check_passed\" AND metric.labels.check_id = \"$check_id\"",
            "aggregations": [{
                "alignmentPeriod": "900s",
                "crossSeriesReducer": "REDUCE_COUNT_FALSE",
                "groupByFields": ["resource.label.project_id", "resource.label.host"],
                "perSeriesAligner": "ALIGN_NEXT_OLDER"
            }],
            "comparison": "COMPARISON_GT",
            "duration": "0s",
            "trigger": { "count": 1 },
            "thresholdValue": 2
        }
    }],
    "alertStrategy": {
        "notificationPrompts": ["OPENED"]
    },
    "combiner": "OR",
    "enabled": false,
    "notificationChannels": $channels_json,
    "severity": "CRITICAL"
}
EOF
)

    gcloud alpha monitoring policies create \
        --project="$GCP_PROJECT_ID" \
        --policy="$policy_json"
}

create_uptime_check() {
    local name=$1
    local path=$2
    local check_period=$3
    local is_fitness=$4
    
    # Set uptime check regions - at least 3 regions must be selected
    local check_regions="usa-virginia,usa-iowa,asia-pacific"
    
    # Set timeout based on check type
    local timeout=10
    if [[ "$is_fitness" == "true" ]]; then
        timeout=60
    fi

    # Create uptime check and store response
    local response=$(gcloud monitoring uptime create "$name" \
        --project="$GCP_PROJECT_ID" \
        --resource-type=uptime-url \
        --resource-labels=host="$SERVICE_URL" \
        --path="/$path" \
        --port=443 \
        --request-method=get \
        --protocol=https \
        --status-classes=2xx \
        --timeout=$timeout \
        --period=$check_period \
        --regions="$check_regions" \
        --format="get(name)")
    
    echo "$response" | sed -n 's/.*\/\([^/]*\)$/\1/p'
}

update_uptime_check() {
    local name=$1
    local path=$2
    local check_period=$3
    local check_id=$4
    local is_fitness=$5
    
    # Set uptime check regions - at least 3 regions must be selected
    local check_regions="usa-virginia,usa-iowa,asia-pacific"
    
    # Set timeout based on check type
    local timeout=10
    if [[ "$is_fitness" == "true" ]]; then
        timeout=60
    fi

    gcloud monitoring uptime update "$check_id" \
        --project="$GCP_PROJECT_ID" \
        --resource-labels=host="$SERVICE_URL" \
        --path="/$path" \
        --port=443 \
        --request-method=get \
        --timeout=$timeout \
        --period=$check_period \
        --set-regions="$check_regions" \
        >/dev/null 2>&1

    echo "$check_id"
}

update_alert_policy() {
    local name=$1
    local check_id=$2
    local policy_id=$3

    echo "Updating alert policy $policy_id for check_id: $check_id" >&2
    local channels_json=$(printf ', "%s"' "${channel_ids[@]}")
    channels_json="[${channels_json:2}]"

    local policy_json=$(cat <<EOF
{
    "name": "projects/$GCP_PROJECT_ID/alertPolicies/$policy_id",
    "displayName": "$name",
    "conditions": [{
        "displayName": "$name Condition",
        "conditionThreshold": {
            "filter": "resource.type = \"uptime_url\" AND metric.type = \"monitoring.googleapis.com/uptime_check/check_passed\" AND metric.labels.check_id = \"$check_id\"",
            "aggregations": [{
                "alignmentPeriod": "900s",
                "crossSeriesReducer": "REDUCE_COUNT_FALSE",
                "groupByFields": ["resource.label.project_id", "resource.label.host"],
                "perSeriesAligner": "ALIGN_NEXT_OLDER"
            }],
            "comparison": "COMPARISON_GT",
            "duration": "0s",
            "trigger": { "count": 1 },
            "thresholdValue": 2
        }
    }],
    "alertStrategy": {
        "notificationPrompts": ["OPENED"]
    },
    "combiner": "OR",
    "enabled": false,
    "notificationChannels": $channels_json,
    "severity": "CRITICAL"
}
EOF
)

    gcloud alpha monitoring policies update "$policy_id" \
        --project="$GCP_PROJECT_ID" \
        --policy="$policy_json"
}

get_display_name() {
    local name=$1
    local file_type=$2
    
    if [[ "$file_type" == *"fitness.config.json" ]]; then
        echo "${name} Fitness Function"
    else
        echo "${name} Health Check"
    fi
}

get_existing_check() {
    local display_name=$1
    gcloud monitoring uptime list-configs \
        --project=$GCP_PROJECT_ID \
        --filter="displayName=\"$display_name\"" \
        --format="value(name)" | sed -n 's/.*\/\([^/]*\)$/\1/p'
}

get_existing_policy() {
    local display_name=$1
    gcloud alpha monitoring policies list \
        --project="$GCP_PROJECT_ID" \
        --filter="displayName=\"$display_name\"" \
        --format="value(name)" | sed -n 's/.*\/\([^/]*\)$/\1/p'
}

process_json_file() {
    local json_file=$1
    local file_name=$(basename "$json_file")
    
    # Check if jq is available
    if ! command -v jq &> /dev/null; then
        echo "Error: jq is required but not installed. Please install jq."
        exit 1
    fi
    
    local apis=$(jq -c '.routes[]' "$json_file")
    
    # Health monitor checks should be more frequent
    local check_period=15
    
    for api in $apis; do
        local path=$(echo "$api" | jq -r '.path')
        local base_name=$(echo "$api" | jq -r '.name')
        local display_name=$(get_display_name "$base_name" "$file_name")
        
        # Determine if this is a fitness check
        local is_fitness="false"
        if [[ "$file_name" == *"fitness.config.json" ]]; then
            is_fitness="true"
        fi
        
        local check_id=$(get_existing_check "$display_name")
        
        if [ -z "$check_id" ]; then
            echo "Creating uptime check: $display_name"
            check_id=$(create_uptime_check "$display_name" "$path" "$check_period" "$is_fitness")
        else
            echo "Updating uptime check: $display_name"
            check_id=$(update_uptime_check "$display_name" "$path" "$check_period" "$check_id" "$is_fitness")
        fi
        
        if [ -n "$check_id" ]; then
            local policy_id=$(get_existing_policy "$display_name")
            
            if [ -z "$policy_id" ]; then
                echo "Creating alert policy: $display_name"
                create_alert_policy "$display_name" "$check_id" >/dev/null 2>&1
            else
                echo "Updating alert policy: $display_name"
                update_alert_policy "$display_name" "$check_id" "$policy_id" >/dev/null 2>&1
            fi
        else
            echo "Error: Failed to manage uptime check for $display_name"
            continue
        fi
    done
}

###########################################
# Main Execution
###########################################

main() {
    echo "Setting up GCP monitoring for Health Monitor Service..."
    echo "Project: $GCP_PROJECT_ID"
    echo "Service: $SERVICE_NAME"
    echo "URL: $SERVICE_URL"
    echo "Emails: ${emails[*]}"
    echo ""
    
    # Check prerequisites
    if ! command -v gcloud &> /dev/null; then
        echo "Error: gcloud CLI is required but not installed."
        exit 1
    fi
    
    # Create notification channels
    create_notification_channels
    
    echo "Using config directory: $CONFIG_DIR"
    for json_file in "${json_files[@]}"; do
        if [ -f "$json_file" ]; then
            echo "Processing $(basename "$json_file")..."
            process_json_file "$json_file"
        else
            echo "Warning: Config file not found: $json_file"
            # Continue instead of exit to process other files
            continue
        fi
    done
    
    echo ""
    echo "Health Monitor uptime checks and alert policies have been created or updated successfully."
    echo "You can view them in the Google Cloud Console:"
    echo "- Uptime checks: https://console.cloud.google.com/monitoring/uptime"
    echo "- Alert policies: https://console.cloud.google.com/monitoring/alerting/policies"
}

main
