#!/usr/bin/env bash
# GNOME opens its app overview right after login, which would cover the head
# unit's startup screen. This installs a tiny GNOME Shell extension that skips
# that overview at login only. Safe to run every time; takes effect from the
# next login. Does nothing outside GNOME.
[ "${XDG_CURRENT_DESKTOP:-}" = "${XDG_CURRENT_DESKTOP%GNOME*}" ] && exit 0
UUID="no-overview@37d2"
DIR="$HOME/.local/share/gnome-shell/extensions/$UUID"
if [ ! -f "$DIR/extension.js" ]; then
  mkdir -p "$DIR"
  cat > "$DIR/metadata.json" <<'JSON'
{ "uuid": "no-overview@37d2", "name": "No overview at login (37 D2)",
  "description": "Skips the app overview at login so the head unit shows first.",
  "shell-version": ["45", "46", "47", "48", "49", "50"] }
JSON
  cat > "$DIR/extension.js" <<'JS'
import * as Main from 'resource:///org/gnome/shell/ui/main.js';

export default class NoOverview {
  enable() {
    if (!Main.layoutManager._startingUp)
      return;
    this._had = Main.sessionMode.hasOverview;
    Main.sessionMode.hasOverview = false;
    this._id = Main.layoutManager.connect('startup-complete', () => {
      Main.sessionMode.hasOverview = this._had;
      Main.layoutManager.disconnect(this._id);
      this._id = null;
    });
  }

  disable() {
    if (this._id) {
      Main.layoutManager.disconnect(this._id);
      this._id = null;
    }
  }
}
JS
fi
gsettings set org.gnome.shell disable-user-extensions false 2>/dev/null
CUR="$(gsettings get org.gnome.shell enabled-extensions 2>/dev/null)"
case "$CUR" in
  *"$UUID"*) ;;
  "@as []"|"[]"|"") gsettings set org.gnome.shell enabled-extensions "['$UUID']" ;;
  *) gsettings set org.gnome.shell enabled-extensions "${CUR%]}, '$UUID']" ;;
esac
exit 0
