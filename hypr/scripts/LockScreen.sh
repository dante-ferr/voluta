#!/usr/bin/env bash
# Session lock launcher. The lock is the SDDM login card drawn by Quickshell
# (session-lock/lock.qml); hyprlock stays as the fallback.
#
#   LockScreen.sh            lock (or do nothing if a locker already runs)
#   LockScreen.sh --running  exit 0 when a Voluta locker or hyprlock is up
#
# Set VOLUTA_LOCKER=hyprlock to skip the Quickshell lock.
# The Quickshell lock must signal that the compositor confirmed the lock
# within a few seconds; otherwise it is stopped and hyprlock takes over, so
# suspend never proceeds with an unlocked session. A locker that crashes while
# the session stays locked is replaced by hyprlock (allow_session_lock_restore).
# --no-fade-in / --grace 0: hyprlock must be fully locked before NVIDIA sleep,
# and must not fade while the DRM node is coming back.

runtime="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"
config="${XDG_CONFIG_HOME:-$HOME/.config}"
lockfile="$runtime/voluta-session-lock.lock"

if [[ ${1:-} == --running ]]; then
    pgrep -u "$(id -u)" -x hyprlock >/dev/null 2>&1 && exit 0
    exec 9>"$lockfile" || exit 1
    flock -n 9 && exit 1
    exit 0
fi

umask 077
state="${XDG_STATE_HOME:-$HOME/.local/state}/voluta/lock"
mkdir -p "$state" || exit 1
log="$state/lock.log"
if [[ -f "$log" && $(stat -c %s "$log") -gt 1048576 ]]; then
    mv -f "$log" "$log.1"
fi

# Serialize hotkey and logind requests. Keep the fd open in the locker so a
# second request cannot create another client competing for the session lock.
exec 9>"$lockfile" || exit 1
ready="$runtime/voluta-lock.ready"
if ! flock -n 9; then
    # An unlocked locker still drawing its reveal must not swallow this request.
    [[ -r $ready && $(<"$ready") == released ]] || exit 0
    flock -w 10 9 || exit 1
fi
exec >>"$log" 2>&1
pgrep -u "$(id -u)" -x hyprlock >/dev/null 2>&1 && exit 0

stamp() { printf '[%s] %s\n' "$(date -Is)" "$*"; }

session_locked() {
    [[ $(timeout --kill-after=1s 2s hyprctl locked 2>/dev/null) == true ]]
}

# Desktop pictures for the unlock bloom: private, in memory, gone with the lock.
shots="$runtime/voluta-lock-shots"

take_shots() {
    rm -rf "$shots"
    command -v grim >/dev/null 2>&1 && mkdir -m 700 "$shots" || return 0
    local output
    for output in $(timeout 1s hyprctl monitors 2>/dev/null | awk '/^Monitor /{print $2}'); do
        timeout --kill-after=1s 1s grim -t ppm -o "$output" "$shots/$output.ppm" 9>&- &
    done
    wait
}

run_hyprlock() {
    rm -rf "$shots"
    if command -v hyprlock >/dev/null 2>&1; then
        stamp "starting hyprlock${1:+ ($1)}"
        exec hyprlock --no-fade-in --grace 0
    fi
    if command -v swaylock >/dev/null 2>&1; then
        exec swaylock -f
    elif command -v gtklock >/dev/null 2>&1; then
        exec gtklock
    fi
    stamp 'ERROR: no supported session locker installed'
    exit 1
}

lock_qml="$config/session-lock/lock.qml"
if [[ ${VOLUTA_LOCKER:-voluta} == hyprlock ]] || ! command -v quickshell >/dev/null 2>&1 \
    || [[ ! -r $lock_qml ]]; then
    run_hyprlock
fi

rm -f "$ready"
pam=login
[[ -r /etc/pam.d/hyprlock ]] && pam=hyprlock
# No entrance animation when locking for suspend (NVIDIA must find it still).
entrance=1
if [[ $(timeout --kill-after=1s 1s busctl get-property org.freedesktop.login1 \
    /org/freedesktop/login1 org.freedesktop.login1.Manager PreparingForSleep 2>/dev/null) == 'b true' ]]; then
    entrance=0
fi
take_shots
stamp 'starting voluta lock'
VOLUTA_LOCK_SHOTS="$shots" VOLUTA_LOCK_ENTRANCE="$entrance" VOLUTA_LOCK_READY="$ready" VOLUTA_LOCK_PAM="$pam" quickshell -p "$lock_qml" 9>&- </dev/null &
locker=$!

# Wait for the lock.qml readiness file (written once the compositor reports
# the session secure), at most 4 seconds.
for _ in $(seq 40); do
    [[ -e $ready ]] && break
    kill -0 "$locker" 2>/dev/null || break
    sleep 0.1
done
if [[ ! -e $ready ]]; then
    stamp 'voluta lock did not secure the session'
    kill "$locker" 2>/dev/null
    wait "$locker" 2>/dev/null
    rm -f "$ready"
    run_hyprlock 'fallback'
fi

wait "$locker"
status=$?
rm -f "$ready"
rm -rf "$shots"
if session_locked; then
    stamp "voluta lock exited status=$status with the session still locked"
    run_hyprlock 'restore'
fi
stamp "unlocked status=$status"
exit 0
