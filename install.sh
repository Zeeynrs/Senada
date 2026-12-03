#!/usr/bin/env bash
# Installer multi-distro untuk Senada Music Player (gratis, bebas iklan, tanpa akun)
# Dapat dijalankan langsung (./install.sh) atau via curl:
#   curl -fsSL https://raw.githubusercontent.com/Zeeynrs/Senada/main/install.sh | bash
set -euo pipefail

REPO_URL="https://github.com/Zeeynrs/Senada.git"
DEFAULT_INSTALL_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/senada"
BIN_DIR="$HOME/.local/bin"
APP_DIR_DESKTOP="$HOME/.local/share/applications"
ICON_DIR="$HOME/.local/share/icons/hicolor/scalable/apps"

export PATH="$BIN_DIR:$PATH"

# Warna output
if [ -t 1 ]; then
    BOLD="\033[1m"
    GREEN="\033[1;32m"
    CYAN="\033[1;36m"
    YELLOW="\033[1;33m"
    RED="\033[1;31m"
    RESET="\033[0m"
else
    BOLD="" GREEN="" CYAN="" YELLOW="" RED="" RESET=""
fi

info() { echo -e "${CYAN}::${RESET} ${BOLD}$*${RESET}"; }
ok()   { echo -e "${GREEN}✓${RESET} $*"; }
warn() { echo -e "${YELLOW}!${RESET} $*"; }
err()  { echo -e "${RED}✗${RESET} $*" >&2; }

usage() {
    cat <<EOF
Penggunaan: ./install.sh [OPSI]

Opsi:
  (tanpa opsi)   Pasang dependensi, launcher ~/.local/bin/senada, dan entri aplikasi
  --no-deps      Lewati pemasangan paket sistem (hanya buat launcher & desktop entry)
  --uninstall    Hapus launcher, ikon, dan entri menu Senada dari sistem
  -h, --help     Tampilkan bantuan ini
EOF
}

uninstall_senada() {
    info "Menghapus instalasi Senada..."
    rm -f "$BIN_DIR/senada"
    rm -f "$APP_DIR_DESKTOP/senada.desktop"
    rm -f "$ICON_DIR/senada.svg"
    if [ -d "$DEFAULT_INSTALL_DIR" ]; then
        rm -rf "$DEFAULT_INSTALL_DIR"
        ok "Direktori aplikasi $DEFAULT_INSTALL_DIR dihapus."
    fi
    update-desktop-database "$APP_DIR_DESKTOP" &>/dev/null || true
    ok "Senada berhasil dihapus. (Konfigurasi di ~/.config/senada & cache di ~/.cache/senada tetap disimpan)."
    exit 0
}

SKIP_DEPS=0
for arg in "$@"; do
    case "$arg" in
        --uninstall|uninstall|remove)
            uninstall_senada
            ;;
        --no-deps)
            SKIP_DEPS=1
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            err "Opsi tidak dikenal: $arg"
            usage
            exit 1
            ;;
    esac
done

# Deteksi distro Linux
DISTRO_ID="unknown"
DISTRO_LIKE=""
DISTRO_NAME="Linux"
if [ -f /etc/os-release ]; then
    # shellcheck disable=SC1091
    . /etc/os-release
    DISTRO_ID="${ID:-unknown}"
    DISTRO_LIKE="${ID_LIKE:-}"
    DISTRO_NAME="${PRETTY_NAME:-${NAME:-Linux}}"
fi

is_arch() {
    [[ "$DISTRO_ID" == "arch" || "$DISTRO_ID" == "manjaro" || "$DISTRO_ID" == "endeavouros" || \
       "$DISTRO_ID" == "cachyos" || "$DISTRO_ID" == "garuda" || "$DISTRO_ID" == "artix" || \
       "$DISTRO_LIKE" == *"arch"* ]] || command -v pacman &>/dev/null
}

apt_has_pkg() {
    apt-cache show "$1" &>/dev/null
}

install_git_if_missing() {
    command -v git &>/dev/null && return 0
    info "Memasang git terlebih dahulu..."
    if command -v pacman &>/dev/null; then
        sudo pacman -S --needed git
    elif command -v apt-get &>/dev/null; then
        sudo apt-get update -qq && sudo apt-get install -y git
    elif command -v dnf &>/dev/null; then
        sudo dnf install -y git
    elif command -v zypper &>/dev/null; then
        sudo zypper install -y git
    elif command -v xbps-install &>/dev/null; then
        sudo xbps-install -Sy git
    elif command -v apk &>/dev/null; then
        sudo apk add git
    else
        err "git belum terpasang. Silakan pasang 'git' secara manual."
        exit 1
    fi
}

SCRIPT_DIR=""
if [ -n "${BASH_SOURCE[0]:-}" ] && [ -f "${BASH_SOURCE[0]}" ]; then
    SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
fi

if [ -n "$SCRIPT_DIR" ] && [ -f "$SCRIPT_DIR/run.py" ] && [ -d "$SCRIPT_DIR/senada" ]; then
    DIR="$SCRIPT_DIR"
else
    install_git_if_missing
    DIR="$DEFAULT_INSTALL_DIR"
    if [ -d "$DIR/.git" ]; then
        info "Memperbarui repositori Senada di $DIR..."
        git -C "$DIR" fetch origin main --quiet || true
        git -C "$DIR" reset --hard origin/main --quiet || true
    else
        info "Mengunduh Senada ke $DIR..."
        mkdir -p "$(dirname "$DIR")"
        rm -rf "$DIR"
        git clone "$REPO_URL" "$DIR"
    fi
fi

# Banner
echo -e "${BOLD}============================================================${RESET}"
echo -e "${BOLD}  Senada Music Player — Bebas Iklan & Tanpa Akun${RESET}"
echo -e "${BOLD}============================================================${RESET}"
if is_arch; then
    ok "Distro terdeteksi: ${BOLD}${DISTRO_NAME}${RESET} ${GREEN}(Direkomendasikan)${RESET}"
else
    info "Distro terdeteksi: ${BOLD}${DISTRO_NAME}${RESET}"
fi
echo ""

install_system_deps() {
    if is_arch; then
        local deps=(pyside6 mpv python-dbus python-mutagen python-segno cava)
        if [[ ! -f "$BIN_DIR/yt-dlp" || ! -x "$BIN_DIR/yt-dlp" ]]; then
            deps+=(yt-dlp)
        fi
        local missing=()
        for p in "${deps[@]}"; do
            pacman -Q "$p" &>/dev/null || missing+=("$p")
        done
        if ((${#missing[@]})); then
            info "Memasang dependensi Arch Linux: ${missing[*]}"
            sudo pacman -S --needed "${missing[@]}" || true
        else
            ok "Semua dependensi paket Arch Linux sudah terpasang."
        fi

    elif command -v apt-get &>/dev/null; then
        info "Memeriksa paket untuk Debian/Ubuntu (apt)..."
        sudo apt-get update -qq
        local apt_pkgs=(python3 python3-venv python3-pip python3-dbus python3-mutagen mpv cava)
        for opt_pkg in libxcb-cursor0 \
            python3-pyside6.qtcore python3-pyside6.qtgui python3-pyside6.qtqml \
            python3-pyside6.qtquick python3-pyside6.qtquickcontrols2 \
            qml6-module-qtquick qml6-module-qtquick-controls \
            qml6-module-qtquick-layouts qml6-module-qtquick-window \
            qml6-module-qtquick-dialogs qml6-module-qt-labs-platform; do
            if apt_has_pkg "$opt_pkg"; then
                apt_pkgs+=("$opt_pkg")
            fi
        done
        info "Memasang paket apt: ${apt_pkgs[*]}"
        sudo apt-get install -y "${apt_pkgs[@]}" || true

    elif command -v dnf &>/dev/null; then
        info "Memasang paket untuk Fedora/RHEL (dnf)..."
        sudo dnf install -y python3 python3-dbus python3-pyside6 python3-mutagen mpv cava || true

    elif command -v zypper &>/dev/null; then
        info "Memasang paket untuk openSUSE (zypper)..."
        sudo zypper install -y python3 python3-dbus-python python3-pyside6 python3-mutagen mpv cava || true

    elif command -v xbps-install &>/dev/null; then
        info "Memasang paket untuk Void Linux (xbps)..."
        sudo xbps-install -Sy python3 python3-PySide6 python3-dbus python3-mutagen mpv cava || true

    elif command -v apk &>/dev/null; then
        info "Memasang paket untuk Alpine Linux (apk)..."
        sudo apk add python3 py3-pyside6 py3-dbus py3-mutagen mpv cava || true
    fi
}

if (( ! SKIP_DEPS )); then
    install_system_deps
fi

# Cek apakah PySide6 tersedia di Python sistem; jika tidak, buat .venv otomatis
PYTHON_CMD="python3 -I"
if python3 -I -c "import PySide6.QtCore, PySide6.QtGui, PySide6.QtQml, PySide6.QtQuickControls2" &>/dev/null; then
    ok "PySide6 (Qt6 QML) sistem siap digunakan."
    if [ -d "$DIR/.venv" ]; then
        rm -rf "$DIR/.venv"
    fi
else
    info "PySide6 sistem tidak ditemukan/belum lengkap. Menyiapkan virtualenv lokal di $DIR/.venv..."
    python3 -m venv --system-site-packages "$DIR/.venv"
    "$DIR/.venv/bin/pip" install --upgrade pip --quiet
    info "Mengunduh PySide6-Essentials melalui pip..."
    "$DIR/.venv/bin/pip" install PySide6-Essentials mutagen segno
    PYTHON_CMD="\"$DIR/.venv/bin/python3\""
    ok "PySide6 berhasil dipasang di $DIR/.venv."
fi

# Zipapp resmi bisa dipakai sebagai modul Python dan diperbarui tanpa sudo.
download_ytdlp() (
    local staging release="https://github.com/yt-dlp/yt-dlp/releases/latest/download"
    command -v curl &>/dev/null && command -v sha256sum &>/dev/null || return 1
    python3 -I -c 'import sys; sys.exit(sys.version_info < (3, 11))' || return 1
    mkdir -p "$BIN_DIR" || return 1
    staging="$(mktemp -d "$BIN_DIR/.senada-yt-dlp.XXXXXX")" || return 1
    trap 'rm -rf -- "$staging"' EXIT
    info "Mengunduh zipapp yt-dlp resmi ke $BIN_DIR/yt-dlp..."
    cd "$staging" &&
        curl -fsSL --max-time 60 "$release/yt-dlp" -o yt-dlp &&
        curl -fsSL --max-time 30 "$release/SHA2-256SUMS" -o SHA2-256SUMS &&
        (awk '$2 == "yt-dlp"' SHA2-256SUMS | sha256sum -c >/dev/null) &&
        chmod +x yt-dlp && mv -n -- yt-dlp "$BIN_DIR/yt-dlp" && [[ -f "$BIN_DIR/yt-dlp" && -x "$BIN_DIR/yt-dlp" ]]
)

install_ytdlp_package() {
    if command -v apt-get &>/dev/null && apt_has_pkg yt-dlp; then
        sudo apt-get install -y yt-dlp
    elif command -v dnf &>/dev/null; then
        sudo dnf install -y yt-dlp
    elif command -v zypper &>/dev/null; then
        sudo zypper install -y yt-dlp
    elif command -v xbps-install &>/dev/null; then
        sudo xbps-install -Sy yt-dlp
    elif command -v apk &>/dev/null; then
        sudo apk add yt-dlp
    fi
}

ensure_ytdlp() {
    if [[ -f "$BIN_DIR/yt-dlp" && -x "$BIN_DIR/yt-dlp" ]]; then
        ok "yt-dlp siap: $BIN_DIR/yt-dlp"
    elif command -v yt-dlp &>/dev/null && { is_arch || python3 -I -c 'import yt_dlp' &>/dev/null; }; then
        ok "yt-dlp siap: $(command -v yt-dlp)"
    elif [ ! -e "$BIN_DIR/yt-dlp" ] && [ ! -L "$BIN_DIR/yt-dlp" ] && download_ytdlp; then
        ok "Zipapp yt-dlp berhasil disiapkan."
    else
        warn "Zipapp yt-dlp tidak dapat disiapkan. Mencoba yt-dlp dari paket sistem."
        if ! command -v yt-dlp &>/dev/null && (( ! SKIP_DEPS )) && ! is_arch; then
            install_ytdlp_package || true
        fi
        if ! command -v yt-dlp &>/dev/null; then
            err "yt-dlp belum tersedia. Pasang yt-dlp melalui pengelola paket atau https://github.com/yt-dlp/yt-dlp."
            return 1
        fi
        ok "yt-dlp siap: $(command -v yt-dlp)"
    fi
}

ensure_ytdlp

# Buat launcher, ikon, dan entri desktop
mkdir -p "$BIN_DIR" "$APP_DIR_DESKTOP" "$ICON_DIR"
cat > "$BIN_DIR/senada" <<SH
#!/bin/sh
export PATH="\$HOME/.local/bin:\$PATH"
exec $PYTHON_CMD "$DIR/run.py" "\$@"
SH
chmod +x "$BIN_DIR/senada"

cp "$DIR/data/senada.svg" "$ICON_DIR/senada.svg"
sed "s|@BIN@|$BIN_DIR/senada|" "$DIR/data/senada.desktop" > "$APP_DIR_DESKTOP/senada.desktop"
update-desktop-database "$APP_DIR_DESKTOP" &>/dev/null || true

echo ""
ok "Instalasi selesai! Jalankan '${BOLD}senada${RESET}' di terminal atau buka ${BOLD}Senada${RESET} dari menu aplikasi."
if [[ ":$PATH:" != *":$BIN_DIR:"* ]]; then
    warn "Pastikan '$BIN_DIR' ada di PATH shell Anda:"
    echo "  export PATH=\"\$HOME/.local/bin:\$PATH\""
fi
