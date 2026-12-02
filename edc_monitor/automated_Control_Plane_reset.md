# Automated Control Plane Reset
Link to the issue I reported in the original repository from which the COGNITUS BIOTECH S.L. EDC connector code is derived: https://github.com/dataspacedatalife/connector/issues/6
## Reason for creating the script
While running the EDC connector, even though my virtual private server (VPS) met or exceeded the minimum hardware requirements, I repeatedly encountered issues with the component called “Control Plane.”

Most of these errors were resolved simply by forcing a restart of this component using the command (assuming the namespace is “datalife”): `kubectl delete pod -l app=cognitus-biotech-controlplane -n datalife`. The most common ones were:

1.  A message appeared on the participant's portal reporting a “Error de catálogo: HTTP 502”. When using the command `kubectl get pods -n datalife` or `kubectl get pods -n datalife -l app=cognitus-biotech-controlplane`, the “Control Plane” pod appeared with the value “0/1” in the “READY” column and the value ‘Running’ in the “STATUS” column. This was the most frequent error.
2. The participant portal displayed the “Error de catálogo: HTTP 401: [{"message":"None of the AuthenticationService implementations validated the credentials","type":"AuthenticationFailed","path":null,"invalidValue":null}]”. Using the command `kubectl logs deploy/cognitus-biotech-controlplane -n datalife | grep -i -E “auth|jwt|jwks|token|error”`, I can determine that the cause was a "java.lang. OutOfMemoryError: unable to create native thread“, caused by repeated failed attempts to execute the ”VcAuthParticipantHeartbeatManager" component, which consumed resources and led to a subsequent authentication failure (Error while retrieving JWKSet).

Therefore, I decided it was necessary to write a Python script to automate this restart process, so I wouldn’t have to constantly monitor when the “Control Plane” fails, manually delete the corresponding pod and force the creation of a new one. 
After verifying that it worked correctly, I thought it would be useful to share the code so that other users experiencing the same errors could use it.

## Attachments
### edc_monitor (Python script)
This script allows you to identify when an error occurred in the “Control Plane” component of your EDC connector and force it to restart. Additionally, you can schedule it to run automatically on a regular basis using Crontab. Optionally, you can also configure it to send an email via SMTP to the person managing the connector if the script is unable to resolve the issue with that connector automatically.

Two versions are attached:

- English version (edc_monitor_en.py)
    [edc_monitor_en.py](https://github.com/cognitus-biotech-sl/avatar-silver-aidg-conector-edc-cognitus/blob/main/edc_monitor/edc_monitor_en.py)

- Spanish version (edc_monitor_es.py)
    [edc_monitor_es.py](https://github.com/cognitus-biotech-sl/avatar-silver-aidg-conector-edc-cognitus/blob/main/edc_monitor/edc_monitor_es.py)

### GNU GENERAL PUBLIC LICENSE
[license_GNU_GPL.txt](https://github.com/cognitus-biotech-sl/avatar-silver-aidg-conector-edc-cognitus/blob/main/edc_monitor/license_GNU_GPL.txt)

### Example of an SMTP configuration file.
File template with environment variables for configuring the email alert service (SMTP).
[env.txt](https://github.com/cognitus-biotech-sl/avatar-silver-aidg-conector-edc-cognitus/blob/main/edc_monitor/env.txt)

## Configuring Crontab for periodic execution of the script
To schedule the script to run automatically at a specific time and date using Cron, follow these steps:
1. Run the command `sudo crontab -e`.
2. If this is your first time, select the text editor you want to use, such as nano.
Add as many lines to the end of the Crontab file as there are executions you want to run at different times or on different days. Below is an example for every day at 7:30 AM (the absolute paths to the files and executables must be modified, and sending errors to the log file created for the script is optional):
`30 07 * * *  . /absolute_path/.env && /usr/bin/python3 /absolute_path/edc_monitor_en.py >> /var/log/edc_monitor.log 2>&1`
3. Save the changes and close the Crontab file.
