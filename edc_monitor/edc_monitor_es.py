#!/usr/bin/env python3
# -*- CODIFICACIÓN: UTF-8 -*-

## @autor     Martín Sende Pombo
## @email      desarrollo@metodocognitus.com
## @github     https://github.com/avatarsilver
## @linkedin    https://www.linkedin.com/in/martin-sende-pombo/

## @Python        3.10.12 or later
## Fecha de creación: 06/05/2026
## Fecha de la última modificación: 15/05/2026
## Nombre del proyecto: dataspacedatalife/connector
## Descripción: Este script te permite identificar cuándo se produjo
## un error en el componente «Control Plane» de tu conector EDC y forzar
## su reinicio.
## Dependencias: Bash 5.1.16(1)-release (x86_64-pc-linux-gnu) y
## crontab 3.0pl1-137ubuntu3.

## IA utilizada como asistente de código: Gemini 3.1 Pro
## @llm      https://deepmind.google/models/gemini/pro/

## Revisión 1.0.0 - Actualización de la función send_email y adición al
## código de la licencia y comentarios adiconales.
## Comentarios adicionales:
## 1. Si quiere que este script se ejecute de forma automática en un
## horario y con una frecuencia predefinidos, puede programar dicha
## ejecución en sistemas Linux usando el comando crontab.
## 2. Opcionalmente, este programa también se puede configurar para que
## envíe un email a través de SMTP a la persona que gestione el conector,
## en caso de que el script no consiguiese solventar el problema con
## dicho conector de forma automática.

## @license    https://www.gnu.org/licenses/gpl-3.0.txt
## @copyright  Copyright © 2026 COGNITUS BIOTECH S.L.
##
## Este programa es software libre: puede redistribuirlo y/o modificarlo
## según los términos de la Licencia Pública General de GNU, tal y como
## la ha publicado la Free Software Foundation, ya sea la versión 3
## de la Licencia o (a su elección) cualquier versión posterior.
##
## Este programa se distribuye con la esperanza de que resulte útil,
## pero SIN NINGUNA GARANTÍA; ni siquiera la garantía implícita de
## COMERCIABILIDAD o IDONEIDAD PARA UN FIN DETERMINADO.  Consulte
## la Licencia Pública General de GNU para obtener más detalles.
##
## Debería haber recibido una copia de la Licencia Pública General
## de GNU junto con este programa.  Si no es así, consulte
## <http://www.gnu.org/licenses/>.

############################
##      INSTRUCCIONES     ##
############################
## Si pretende habilitar la función de envío de un email de alerta,
## a fin de que se notifiquen las situaciones en las que este script
## no fuese capaz de lograr que el "Control Plane" vuelva a estar
## operativo, deberá cargar las variables de entorno que se utilizan
## en el apartado "2. CONFIGURACIÓN DE CORREO ELECTRÓNICO
## (SMTP)". Estas pueden estar contenidas en un archivo de texto
## plano, como el fichero ".env" que se comparte como plantilla y,
## cargarse con el comando source que puede ejecutar Cron antes de
## este programa.

############################
##     IMPORTACIONES      ##
############################
import subprocess
import smtplib
import time
import os
from datetime import datetime
from email.mime.text import MIMEText

############################
##       CONSTANTES       ##
############################
VERSION="1.0.0"

############################
##       VARIABLES        ##
############################
# ==============================================================================
# 1. CONFIGURACIÓN DE LOS CONECTORES A MONITORIZAR
# ==============================================================================
# Puedes añadir tantos conectores como necesites a esta lista.
CONNECTORS = [
    {"name": "conector-1", "namespace": "datalife"},
    # {"name": "conector-2", "namespace": "datalife"},
    # {"name": "conector-n", "namespace": "espacio-datos"}
]

# ==============================================================================
# 2. CONFIGURACIÓN DE CORREO ELECTRÓNICO (SMTP)
# ==============================================================================
SMTP_SERVER = os.environ.get("SERVER")
if not SMTP_SERVER:
    print("Advertencia: No se encontró la variable de entorno 'SERVER'. El envío de correos podría fallar.")
SMTP_PORT = os.environ.get("PORT")
if not SMTP_PORT:
    print("Advertencia: No se encontró la variable de entorno 'PORT'. El envío de correos podría fallar.")
SMTP_USER = os.environ.get("EMAIL1")
if not SMTP_USER:
    print("Advertencia: No se encontró la variable de entorno 'EMAIL1'. El envío de correos podría fallar.")
EMAIL_TO = os.environ.get("EMAIL2")
if not EMAIL_TO:
    print("Advertencia: No se encontró la variable de entorno 'EMAIL2'. El envío de correos podría fallar.")
SMTP_PASS = os.environ.get("PASS")
if not SMTP_PASS:
    print("Advertencia: No se encontró la variable de entorno 'PASS'. El envío de correos podría fallar.")

# ==============================================================================
# 3. CONFIGURACIÓN DEL SISTEMA
# ==============================================================================
LOG_FILE = "/var/log/edc_monitor.log"
KUBECTL_CMD = "kubectl"

# ¡IMPORTANTE PARA CRON!: Cron no carga las variables de entorno del usuario.
# Debemos especificar dónde está el archivo de configuración de Kubernetes.
# Cámbialo si usas un usuario distinto a root (ej. "/home/ubuntu/.kube/config")
os.environ["KUBECONFIG"] = "/root/.kube/config"
os.environ["PATH"] += os.pathsep + "/usr/local/bin" + os.pathsep + "/usr/bin"

############################
##       FUNCIONES        ##
############################
def write_log(message):
    """Escribe un mensaje en la terminal y en el archivo de registro con fecha y hora."""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    log_line = f"[{timestamp}] {message}\n"
    print(log_line.strip())
    
    try:
        # Aseguramos que el directorio donde debe residir el registro existe.
        log_dir = os.path.dirname(LOG_FILE)
        if log_dir and not os.path.exists(log_dir):
            os.makedirs(log_dir, exist_ok=True)

        # En Python, abrir un archivo en modo 'a' (append) lo crea
        # automáticamente si no existe.
        with open(LOG_FILE, "a") as f:
            f.write(log_line)
    except PermissionError:
        print(f"[{timestamp}] Error: No hay permisos para crear o escribir en {LOG_FILE}. Asegúrate de ejecutar con privilegios suficientes (sudo).")
    except Exception as e:
        print(f"[{timestamp}] Error inesperado al gestionar el archivo de log: {e}")

def send_email(subject, body):
    """Envía un correo electrónico de alerta."""
    # Validación extendida usando el operador OR para asegurar
    # que toda la config está presente.
    if not SMTP_SERVER or not SMTP_PORT or not SMTP_USER or not EMAIL_TO or not SMTP_PASS:
        write_log("ERROR: La configuración SMTP está incompleta (falta alguna variable de entorno). Saltando el envío del correo.")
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
        write_log(f"Email de alerta enviado a {EMAIL_TO} correctamente.")
    except Exception as e:
        write_log(f"ERROR: No se pudo enviar el email. Revisa la configuración SMTP. Detalles: {e}")

def run_cmd(cmd):
    """Ejecuta un comando en la terminal de Linux y devuelve su salida."""
    result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    return result.stdout.strip(), result.stderr.strip(), result.returncode

def check_connector(connector):
    """Comprueba la salud de un conector, lo reinicia si falla y verifica la solución."""
    name = connector["name"]
    ns = connector["namespace"]
    write_log(f"--- Iniciando revisión del conector: {name} ---")

    # ---------------------------------------------------------
    # PASO A: Comprobar el estado del pod (0/1 y Running)
    # ---------------------------------------------------------
    cmd_status = f"{KUBECTL_CMD} get pods -n {ns} -l app={name}-controlplane --no-headers"
    stdout, stderr, code = run_cmd(cmd_status)

    if code != 0:
        write_log(f"Fallo al ejecutar kubectl. Detalles: {stderr}")
        return

    if not stdout:
        write_log(f"AVISO: No se encontró el pod del controlplane para {name}.")
        return

    is_failing = False
    error_reason = ""
    parts = stdout.split()
    
    if len(parts) >= 3:
        ready = parts[1]
        status = parts[2]
        if ready == "0/1" and status == "Running":
            is_failing = True
            error_reason = "El pod está atascado en estado '0/1 Running'."

    # ---------------------------------------------------------
    # PASO B: Comprobar los logs (si no está fallando por el estado 0/1)
    # ---------------------------------------------------------
    if not is_failing:
        # Analizamos las últimas 300 líneas en busca de los patrones
        # de error indicados.
        cmd_logs = f"{KUBECTL_CMD} logs deploy/{name}-controlplane -n {ns} --tail=300 | grep -i -E 'auth|jwt|jwks|token|error'"
        log_stdout, _, _ = run_cmd(cmd_logs)
        
        if log_stdout:
            is_failing = True
            error_reason = f"Se detectaron palabras clave de error en los logs del Control Plane:\n\n{log_stdout[:500]}...\n[Truncado]"

    # ---------------------------------------------------------
    # PASO C: Acción correctiva y verificación
    # ---------------------------------------------------------
    if is_failing:
        write_log(f"¡ALERTA DETECTADA! El conector {name} presenta fallos. Motivo:\n{error_reason}")
        write_log(f"Ejecutando acción correctiva: Forzando reinicio del pod {name}-controlplane...")
        
        # Eliminar el pod.
        run_cmd(f"{KUBECTL_CMD} delete pod -l app={name}-controlplane -n {ns}")
        
        write_log("Esperando 60 segundos para permitir que el nuevo pod se inicialice y conecte con Vault/Keycloak...")
        time.sleep(60)
        
        # Verificar la resolución.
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
            write_log(f"ÉXITO: El conector {name} se ha recuperado correctamente tras el reinicio automático.")
        else:
            msg = f"FALLO CRÍTICO: El conector {name} no ha logrado recuperarse tras el reinicio.\nEstado actual: {stdout_verify}"
            write_log(msg)
            # Enviar email de aviso porque la autorecuperación falló.
            subject = f"⚠️ ALERTA EDC: Fallo persistente en conector {name}"
            body = f"El sistema de monitorización detectó un problema en el conector '{name}'.\n\nMOTIVO ORIGINAL:\n{error_reason}\n\nACCIÓN TOMADA:\nSe forzó el reinicio del pod (kubectl delete pod).\n\nRESULTADO:\nEl componente NO se ha recuperado. Estado actual: {stdout_verify}\n\nPor favor, accede al servidor para revisar manualmente la incidencia."
            send_email(subject, body)
    else:
        write_log(f"OK: El conector {name} funciona con normalidad.")

############################
##       EJECUCIÓN        ##
############################
if __name__ == "__main__":
    write_log("================ INICIO DE EJECUCIÓN ================")
    for conn in CONNECTORS:
        check_connector(conn)
    write_log("================ FIN DE EJECUCIÓN ================\n")
################################################################################