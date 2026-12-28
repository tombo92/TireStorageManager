#!/usr/bin/env bash
# Install, update or remove TireStorageManager as a systemd service.
#
#   sudo ./install-linux.sh [--port 5000] [--name "Reifenmanager"]
#                           [--data-dir DIR] [--binary FILE]
#   sudo ./install-linux.sh --uninstall [--purge]
#
# Running it again updates the program. Settings and data are kept.
set -euo pipefail

SERVICE=tirestoragemanager
USER_NAME=tsm
INSTALL_DIR=/opt/tirestoragemanager
DATA_DIR=/var/lib/tirestoragemanager
ENV_FILE=/etc/tirestoragemanager.env
BINARY=""
PORT=""
NAME=""
DATA_ARG=""
UNINSTALL=0
PURGE=0
RELEASES=https://github.com/tombo92/TireStorageManager/releases/latest/download

die() { echo "Error: $*" >&2; exit 1; }

while [ $# -gt 0 ]; do
    case "$1" in
        --port)      PORT=${2:?--port needs a value}; shift 2 ;;
        --name)      NAME=${2:?--name needs a value}; shift 2 ;;
        --data-dir)  DATA_ARG=${2:?--data-dir needs a value}; shift 2 ;;
        --binary)    BINARY=${2:?--binary needs a value}; shift 2 ;;
        --uninstall) UNINSTALL=1; shift ;;
        --purge)     PURGE=1; shift ;;
        -h|--help)   sed -n '2,9p' "$0"; exit 0 ;;
        *)           die "unknown option $1" ;;
    esac
done

[ "$(id -u)" -eq 0 ] || die "please run with sudo"
command -v systemctl >/dev/null || die "systemd is required"

# Keep what an earlier installation chose.
env_value() {
    if [ -f "$ENV_FILE" ]; then
        sed -n "s/^$1=\"\{0,1\}\([^\"]*\)\"\{0,1\}$/\1/p" "$ENV_FILE" | tail -n1
    fi
}
OLD_DATA=$(env_value TSM_DATA_DIR)
OLD_PORT=$(env_value TSM_PORT)
OLD_NAME=$(env_value TSM_APP_NAME)
DATA_DIR=${DATA_ARG:-${OLD_DATA:-$DATA_DIR}}
DATA_DIR=${DATA_DIR%/}
PORT=${PORT:-${OLD_PORT:-5000}}
NAME=${NAME:-${OLD_NAME:-Reifenmanager}}

case "$DATA_DIR" in /*/*) ;; *) die "--data-dir must be an absolute path below a top-level folder" ;; esac
case "$DATA_DIR" in *[[:space:]\"]*|*/..*) die "--data-dir must not contain spaces, quotes or .." ;; esac
case "$DATA_DIR" in /home/*|/root/*) die "--data-dir must not be in a home folder (the service cannot reach it)" ;; esac

if [ "$UNINSTALL" -eq 1 ]; then
    systemctl disable --now tirestoragemanager-restart.timer tirestoragemanager.service 2>/dev/null || true
    rm -f /etc/systemd/system/tirestoragemanager.service \
          /etc/systemd/system/tirestoragemanager-restart.service \
          /etc/systemd/system/tirestoragemanager-restart.timer
    systemctl daemon-reload
    rm -rf /opt/tirestoragemanager
    if [ "$PURGE" -eq 1 ]; then
        # Only what the program itself created, never the whole folder.
        rm -rf "${DATA_DIR:?}/db" "${DATA_DIR:?}/backups" "${DATA_DIR:?}/logs"
        rm -f "${DATA_DIR:?}/secret.key" /etc/tirestoragemanager.env
        rmdir "${DATA_DIR:?}" 2>/dev/null || true
        echo "Removed, including all data."
    else
        echo "Removed. Data is still in $DATA_DIR."
    fi
    exit 0
fi

case "$PORT" in *[!0-9]*|"") die "invalid port: $PORT" ;; esac
[ "$PORT" -ge 1024 ] && [ "$PORT" -le 65535 ] || die "port must be 1024-65535"
case "$NAME" in *'"'*|*$'\n'*) die "quotes are not allowed in the name" ;; esac

TMP=$(mktemp -d)
trap 'rm -rf "${TMP:?}"' EXIT
if [ -z "$BINARY" ]; then
    case "$(uname -m)" in
        x86_64)        ARCH=x86_64 ;;
        aarch64|arm64) ARCH=aarch64 ;;
        *)             die "no build for $(uname -m)" ;;
    esac
    # The ZIP bundle ships the program next to this script.
    BINARY="$(dirname "$(readlink -f "$0")")/TireStorageManager-linux-$ARCH"
    if [ ! -f "$BINARY" ]; then
        echo "Downloading the latest release ..."
        curl -fL --proto '=https' -o "$TMP/app" "$RELEASES/TireStorageManager-linux-$ARCH"
        BINARY="$TMP/app"
    fi
fi
[ -f "$BINARY" ] || die "file not found: $BINARY"

id "$USER_NAME" >/dev/null 2>&1 || \
    useradd --system --user-group --no-create-home --shell /usr/sbin/nologin "$USER_NAME"

systemctl stop "$SERVICE.service" 2>/dev/null || true

# Safety copy before an update; the service is stopped, so the files are complete.
if [ -f "$DATA_DIR/db/wheel_storage.db" ]; then
    SAVED="$DATA_DIR/backups/pre_upgrade_$(date +%Y%m%d-%H%M%S)"
    mkdir -p "$SAVED"
    cp -p "$DATA_DIR"/db/wheel_storage.db* "$SAVED/"
    echo "Database saved to $SAVED/"
fi

# The service owns the program directory, so the self-update can replace it.
install -d -o "$USER_NAME" -g "$USER_NAME" -m 755 "$INSTALL_DIR"
install -d -o "$USER_NAME" -g "$USER_NAME" -m 750 "$DATA_DIR" \
    "$DATA_DIR/db" "$DATA_DIR/backups" "$DATA_DIR/logs"
install -o "$USER_NAME" -g "$USER_NAME" -m 755 "$BINARY" "$INSTALL_DIR/TireStorageManager"
chown -R "$USER_NAME:$USER_NAME" "$DATA_DIR/db" "$DATA_DIR/backups" "$DATA_DIR/logs"

# Own lines in the environment file (e.g. TSM_LOG_LEVEL) survive an update.
{
    printf 'TSM_DATA_DIR="%s"\nTSM_PORT="%s"\nTSM_APP_NAME="%s"\n' "$DATA_DIR" "$PORT" "$NAME"
    if [ -f "$ENV_FILE" ]; then
        grep -vE '^(TSM_DATA_DIR|TSM_PORT|TSM_APP_NAME)=' "$ENV_FILE" || true
    fi
} > "$TMP/env"
install -m 640 -g "$USER_NAME" "$TMP/env" "$ENV_FILE"

cat > /etc/systemd/system/tirestoragemanager.service <<UNIT
[Unit]
Description=TireStorageManager
After=network-online.target
Wants=network-online.target

[Service]
User=$USER_NAME
Group=$USER_NAME
EnvironmentFile=$ENV_FILE
ExecStart=$INSTALL_DIR/TireStorageManager
Restart=always
RestartSec=3
NoNewPrivileges=true
# /usr, /boot and /etc stay read-only; a second backup target under /mnt or
# /media stays writable if the user tsm may write there.
ProtectSystem=full
ProtectHome=true
PrivateTmp=true

[Install]
WantedBy=multi-user.target
UNIT

# Daily restart at 03:00, as on Windows: the start checks for updates.
cat > /etc/systemd/system/tirestoragemanager-restart.service <<UNIT
[Unit]
Description=Restart TireStorageManager

[Service]
Type=oneshot
ExecStart=$(command -v systemctl) try-restart $SERVICE.service
UNIT
cat > /etc/systemd/system/tirestoragemanager-restart.timer <<UNIT
[Unit]
Description=Daily restart of TireStorageManager

[Timer]
OnCalendar=*-*-* 03:00:00

[Install]
WantedBy=timers.target
UNIT

systemctl daemon-reload
systemctl enable --now "$SERVICE.service" tirestoragemanager-restart.timer
echo "Running on port $PORT. Data: $DATA_DIR"
echo "Firewall (if active): allow the port for your local network only."
