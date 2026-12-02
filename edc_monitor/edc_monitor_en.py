#!/usr/bin/env python3
# -*- ENCODING: UTF-8 -*-

## @author     Martín Sende Pombo
## @email      desarrollo@metodocognitus.com
## @github     https://github.com/avatarsilver
## @linkedin    https://www.linkedin.com/in/martin-sende-pombo/

## @Python        3.10.12 or later
## Create Date: 06/05/2026
## Date of last modification: 15/05/2026
## Project Name: dataspacedatalife/connector
## Description: This script allows you to identify when an error occurred
## in the “Control Plane” component of your EDC connector and force it to
## restart.
## Dependencies: Bash 5.1.16(1)-release (x86_64-pc-linux-gnu) and
## crontab 3.0pl1-137ubuntu3.

## AI used as a code assistant: Gemini 3.1 Pro
## @llm      https://deepmind.google/models/gemini/pro/

## Revision 1.0.0 - Update to the send_email function and addition of
## the license to the code and additional comments.
## Additional comments:
## 1. If you want this script to run automatically at a predefined
## time and frequency, you can schedule it on Linux systems using the
## crontab command.
## 2. Optionally, this program can also be configured to send an email
## via SMTP to the person managing the connector, in case the script
## is unable to resolve the issue with that connector automatically.

## @license    https://www.gnu.org/licenses/gpl-3.0.txt
## @copyright  Copyright © 2026 COGNITUS BIOTECH S.L.
##
## This program is free software: you can redistribute it and/or modify
## it under the terms of the GNU General Public License as published by
## the Free Software Foundation, either version 3 of the License, or
## (at your option) any later version.
##
## This program is distributed in the hope that it will be useful,
## but WITHOUT ANY WARRANTY; without even the implied warranty of
## MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
## GNU General Public License for more details.
##
## You should have received a copy of the GNU General Public License
## along with this program.  If not, see <http://www.gnu.org/licenses/>.

############################
##      INSTRUCTIONS      ##
############################
## If you wish to enable the email alert feature to be notified of
## situations in which this script is unable to restore the “Control
## Plane” to operational status, you must load the environment
## variables used in the “2. EMAIL SETUP (SMTP)” section. These
## can be contained in a plain text file, such as the “.env” file
## provided as a template, and loaded using the `source` command,
## which Cron can execute before this program.

############################
##         IMPORTS        ##
############################
import subprocess
import smtplib
import time
import os
from datetime import datetime
from email.mime.text import MIMEText

############################
##        CONSTANTS       ##
############################
VERSION="1.0.0"

############################
##       VARIABLES        ##
############################
# ==============================================================================
# 1. CONFIGURATION OF THE CONNECTORS TO BE MONITORED
# ==============================================================================
# You can add as many connectors as you need to this list.
CONNECTORS = [
    {"name": "conector-1", "namespace": "datalife"},
    # {"name": "conector-2", "namespace": "datalife"},
    # {"name": "conector-n", "namespace": "espacio-datos"}
]

# ==============================================================================
# 2. EMAIL SETUP (SMTP)
# ==============================================================================
SMTP_SERVER = os.environ.get("SERVER")
if not SMTP_SERVER:
    print("Warning: The ‘SERVER’ environment variable was not found. Email delivery may fail.")
SMTP_PORT = os.environ.get("PORT")
if not SMTP_PORT:
    print("Warning: The ‘PORT’ environment variable was not found. Email delivery may fail.")
SMTP_USER = os.environ.get("EMAIL1")
if not SMTP_USER:
    print("Warning: The ‘EMAIL1’ environment variable was not found. Email delivery may fail.")
EMAIL_TO = os.environ.get("EMAIL2")
if not EMAIL_TO:
    print("Warning: The ‘EMAIL2’ environment variable was not found. Email delivery may fail.")
SMTP_PASS = os.environ.get("PASS")
if not SMTP_PASS:
    print("Warning: The ‘PASS’ environment variable was not found. Email delivery may fail.")

# ==============================================================================
# 3. SYSTEM SETUP
# ==============================================================================
LOG_FILE = "/var/log/edc_monitor.log"
KUBECTL_CMD = "kubectl"

# IMPORTANT FOR CRON!: Cron does not load the user's environment variables.
# You must specify the location of the Kubernetes configuration file.
# Change this if you are using a user other than root (e.g., “/home/ubuntu/.kube/config”)
os.environ["KUBECONFIG"] = "/root/.kube/config"
os.environ["PATH"] += os.pathsep + "/usr/local/bin" + os.pathsep + "/usr/bin"

############################
##       FUNCTIONS        ##
############################
def write_log(message):
    """Write a message to the terminal and to the log file, including the date and time."""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    log_line = f"[{timestamp}] {message}\n"
    print(log_line.strip())
    
    try:
        # We ensure that the directory where the log should be located exists.
        log_dir = os.path.dirname(LOG_FILE)
        if log_dir and not os.path.exists(log_dir):
            os.makedirs(log_dir, exist_ok=True)

        # In Python, opening a file in ‘a’ mode (append) automatically
        # creates it if it doesn't exist.
        with open(LOG_FILE, "a") as f:
            f.write(log_line)
    except PermissionError:
        print(f"[{timestamp}] Error: You do not have permission to create or write to {LOG_FILE}. Make sure you are running with sufficient privileges (sudo).")
    except Exception as e:
        print(f"[{timestamp}] Unexpected error while processing the log file: {e}")

def send_email(subject, body):
    """Send an alert email."""
    # Extended validation using the OR operator to ensure that
    # all configuration elements are present.
    if not SMTP_SERVER or not SMTP_PORT or not SMTP_USER or not EMAIL_TO or not SMTP_PASS:
        write_log("ERROR: The SMTP configuration is incomplete (some environment variables are missing). Skipping the email send.")
        return
        
    msg = MIMEText(body)
    msg['Subject'] = subject
    msg['From'] = SMTP_USER
    msg['To'] = EMAIL_TO
    try:
        with smtplib.SMTP(SMTP_SERVER, SMTP_PORT) as server:
            server.starttls()
            server.login(SMTP_USER, SMTP_PASS)
            server.send_message(msg)
        write_log(f"The alert email has been successfully sent to {EMAIL_TO}.")
    except Exception as e:
        write_log(f"ERROR: The email could not be sent. Please check your SMTP settings. Details: {e}")

def run_cmd(cmd):
    """Runs a command in the Linux terminal and returns its output."""
    result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    return result.stdout.strip(), result.stderr.strip(), result.returncode

def check_connector(connector):
    """Check the status of a connector, reset it if it fails, and verify that the issue has been resolved."""
    name = connector["name"]
    ns = connector["namespace"]
    write_log(f"--- Starting the connector inspection: {name} ---")

    # ---------------------------------------------------------
    # STEP A: Check the pod's status (0/1 & Running)
    # ---------------------------------------------------------
    cmd_status = f"{KUBECTL_CMD} get pods -n {ns} -l app={name}-controlplane --no-headers"
    stdout, stderr, code = run_cmd(cmd_status)

    if code != 0:
        write_log(f"Error running kubectl. Details: {stderr}")
        return

    if not stdout:
        write_log(f"NOTICE: The Controlplane pod for {name} was not found.")
        return

    is_failing = False
    error_reason = ""
    parts = stdout.split()
    
    if len(parts) >= 3:
        ready = parts[1]
        status = parts[2]
        if ready == "0/1" and status == "Running":
            is_failing = True
            error_reason = "The pod is stuck in the ‘0/1 Running’ state."

    # ---------------------------------------------------------
    # STEP B: Check the logs (if it isn't failing due to status 0/1)
    # ---------------------------------------------------------
    if not is_failing:
        # We analyzed the last 300 lines of code for the specified
        # error patterns.
        cmd_logs = f"{KUBECTL_CMD} logs deploy/{name}-controlplane -n {ns} --tail=300 | grep -i -E 'auth|jwt|jwks|token|error'"
        log_stdout, _, _ = run_cmd(cmd_logs)
        
        if log_stdout:
            is_failing = True
            error_reason = f"Error keywords were detected in the Control Plane logs:\n\n{log_stdout[:500]}...\n[Truncated]"

    # ---------------------------------------------------------
    # STEP C: Corrective Action and verification
    # ---------------------------------------------------------
    if is_failing:
        write_log(f"ALERT DETECTED! The {name} connector is malfunctioning. Reason:\n{error_reason}")
        write_log(f"Performing corrective action: Forcing a restart of the {name}-controlplane pod...")
        
        # Remove the pod.
        run_cmd(f"{KUBECTL_CMD} delete pod -l app={name}-controlplane -n {ns}")
        
        write_log("Waiting 60 seconds to allow the new pod to initialize and connect to Vault/Keycloak...")
        time.sleep(60)
        
        # Check the resolution.
        stdout_verify, _, _ = run_cmd(cmd_status)
        is_solved = False
        if stdout_verify:
            parts_verify = stdout_verify.split()
            if len(parts_verify) >= 3:
                ready_v = parts_verify[1]
                status_v = parts_verify[2]
                if ready_v == "1/1" and status_v == "Running":
                    is_solved = True
        
        if is_solved:
            write_log(f"SUCCESS: The {name} connector has been successfully restored after the automatic restart.")
        else:
            msg = f"CRITICAL ERROR: The {name} connector failed to recover after the restart.\nCurrent status: {stdout_verify}"
            write_log(msg)
            # Send a notification email because self-recovery failed.
            subject = f"⚠️ EDC ALERT: Persistent failure in connector {name}"
            body = f"The monitoring system detected a problem with the ‘{name}’ connector.\n\nORIGINAL REASON:\n{error_reason}\n\nACTION TAKEN:\nThe pod was force-restarted (kubectl delete pod).\n\nRESULT:\nThe component has NOT recovered. Current status: {stdout_verify}\n\nPlease log in to the server to manually review the incident."
            send_email(subject, body)
    else:
        write_log(f"OK: The {name} connector is working normally.")

############################
##       EXECUTION        ##
############################
if __name__ == "__main__":
    write_log("================ START OF EXECUTION ================")
    for conn in CONNECTORS:
        check_connector(conn)
    write_log("================ END OF EXECUTION ================\n")
################################################################################