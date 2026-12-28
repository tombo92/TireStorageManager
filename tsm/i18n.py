#!/usr/bin/env python
"""
Lightweight i18n for TireStorageManager.

Supported locales: de (default), en.
Translations are plain Python dicts — no .po/.mo compilation needed,
works transparently inside a PyInstaller bundle.

Usage in Python:
    from tsm.i18n import gettext as _
    flash(_("settings_saved"))

Usage in Jinja2 templates (injected via context processor):
    {{ _("settings_saved") }}
"""
from __future__ import annotations

from flask import g, has_request_context

# ── Supported locales ─────────────────────────────────────────────────────────
SUPPORTED_LOCALES: list[str] = ["de", "en"]
DEFAULT_LOCALE: str = "de"

# ── Translation catalogue ──────────────────────────────────────────────────────
# Keys are stable identifiers (snake_case).
# Add new keys to BOTH locales to keep them in sync.
_CATALOGUE: dict[str, dict[str, str]] = {
    # ── Navigation ─────────────────────────────────────────────
    "nav_wheelsets":        {"de": "Radsätze",          "en": "Wheel Sets"},
    "nav_positions":        {"de": "Positionen",        "en": "Positions"},
    "nav_backups":          {"de": "Backups",           "en": "Backups"},
    "nav_settings":         {"de": "Einstellungen",     "en": "Settings"},
    "nav_impressum":        {"de": "Impressum",         "en": "Imprint"},
    "search_placeholder":   {"de": "Suche (Name, Kennzeichen, Fahrzeug, Notiz)",
                             "en": "Search (name, plate, vehicle, note)"},

    # ── Flash messages ──────────────────────────────────────────
    "fill_required_fields": {
        "de": "Bitte alle Pflichtfelder ausfüllen.",
        "en": "Please fill in all required fields.",
    },
    "invalid_position": {
        "de": "Ungültige Position.",
        "en": "Invalid position.",
    },
    "position_disabled": {
        "de": "Position ist gesperrt und kann nicht verwendet werden.",
        "en": "Position is disabled and cannot be used.",
    },
    "position_occupied": {
        "de": "Position ist bereits belegt.",
        "en": "Position is already occupied.",
    },
    "position_conflict": {
        "de": "Position bereits belegt oder Datenkonflikt.",
        "en": "Position already occupied or data conflict.",
    },
    "wheelset_created": {
        "de": "Radsatz wurde angelegt.",
        "en": "Wheel set was created.",
    },
    "wheelset_updated": {
        "de": "Radsatz wurde aktualisiert.",
        "en": "Wheel set was updated.",
    },
    "wheelset_deleted": {
        "de": "Radsatz wurde sicher gelöscht.",
        "en": "Wheel set was deleted.",
    },
    "target_position_disabled": {
        "de": "Zielposition ist gesperrt und kann nicht verwendet werden.",
        "en": "Target position is disabled and cannot be used.",
    },
    "data_conflict": {
        "de": "Datenkonflikt beim Speichern.",
        "en": "Data conflict while saving.",
    },
    "confirm_failed": {
        "de": "Bestätigung fehlgeschlagen (Kennzeichen stimmt nicht).",
        "en": "Confirmation failed (licence plate does not match).",
    },
    "settings_saved": {
        "de": "Einstellungen gespeichert.",
        "en": "Settings saved.",
    },
    "settings_error": {
        "de": "Fehler beim Speichern.",
        "en": "Error while saving.",
    },
    "positions_reset": {
        "de": "Positionen auf Standard zurückgesetzt.",
        "en": "Positions reset to defaults.",
    },
    "positions_min_one": {
        "de": "Mindestens eine Position erforderlich.",
        "en": "At least one position is required.",
    },
    "positions_saved": {
        "de": "{n} Positionen gespeichert.",
        "en": "{n} positions saved.",
    },
    "backup_created": {
        "de": "Backup wurde erstellt.",
        "en": "Backup was created.",
    },
    "backup_failed": {
        "de": "Backup fehlgeschlagen: {e}",
        "en": "Backup failed: {e}",
    },
    "csv_created": {
        "de": "CSV-Export wurde erstellt.",
        "en": "CSV export was created.",
    },
    "csv_failed": {
        "de": "CSV-Export fehlgeschlagen: {e}",
        "en": "CSV export failed: {e}",
    },
    "update_exe_only": {
        "de": "Update kann nur in der installierten Version (EXE) durchgeführt werden.",
        "en": "Updates can only be applied in the installed version (EXE).",
    },
    "update_installed": {
        "de": "Update wurde installiert — der Dienst wird neu gestartet.",
        "en": "Update installed — the service will restart.",
    },
    "update_none": {
        "de": "Kein Update verfügbar oder Update fehlgeschlagen.",
        "en": "No update available or update failed.",
    },
    "update_failed": {
        "de": "Update fehlgeschlagen: {e}",
        "en": "Update failed: {e}",
    },

    # ── Settings page labels ────────────────────────────────────
    "settings_title":           {"de": "Einstellungen",         "en": "Settings"},
    "settings_appearance":      {"de": "Erscheinungsbild",      "en": "Appearance"},
    "settings_dark_mode":       {"de": "Dark Mode",             "en": "Dark Mode"},
    "settings_language":        {"de": "Sprache / Language",    "en": "Sprache / Language"},
    "settings_backup":          {"de": "Backup",                "en": "Backup"},
    "settings_backup_interval": {
        "de": "Backup-Intervall (Minuten)",
        "en": "Backup interval (minutes)",
    },
    "settings_backup_copies":   {
        "de": "Anzahl Sicherungskopien",
        "en": "Number of backup copies",
    },
    "settings_save":            {"de": "Speichern",             "en": "Save"},
    "settings_backup_now":      {
        "de": "Backup jetzt erstellen",
        "en": "Create backup now",
    },
    "settings_positions_title": {
        "de": "Lagerplatz-Positionen",
        "en": "Storage Positions",
    },
    "settings_positions_desc": {
        "de": "Positionen komplett anpassen — eigene Positionsnamen vergeben, "
              "Reihenfolge festlegen, oder auf den Standard zurücksetzen.",
        "en": "Fully customise positions — define your own names, set the order, "
              "or reset to defaults.",
    },
    "settings_manage_positions": {
        "de": "Positionen verwalten",
        "en": "Manage positions",
    },
    "settings_updates_title":   {"de": "Updates",               "en": "Updates"},
    "settings_auto_update": {
        "de": "Automatische Updates (03:00 Uhr)",
        "en": "Automatic updates (03:00)",
    },
    "settings_auto_update_hint": {
        "de": "Wenn aktiviert, wird beim Neustart des Dienstes automatisch auf die "
              "neueste Version aktualisiert.",
        "en": "When enabled, the service automatically updates to the latest version "
              "on restart.",
    },
    "settings_current_version": {
        "de": "Aktuelle Version",
        "en": "Current version",
    },
    "settings_available":       {"de": "verfügbar",             "en": "available"},
    "settings_up_to_date":      {"de": "Aktuell",               "en": "Up to date"},
    "settings_check_now":       {"de": "Jetzt prüfen",          "en": "Check now"},
    "settings_update_now": {
        "de": "Jetzt aktualisieren & neustarten",
        "en": "Update now & restart",
    },
    "settings_release_notes":   {"de": "Änderungen:",           "en": "Release notes:"},

    # ── Index page ──────────────────────────────────────────────
    "index_title":              {"de": "Übersicht",             "en": "Overview"},
    "index_total":              {"de": "Gesamt",                "en": "Total"},
    "index_occupied":           {"de": "Belegt",                "en": "Occupied"},
    "index_free":               {"de": "Frei",                  "en": "Free"},
    "index_next_free":          {"de": "Nächste freie Position", "en": "Next free position"},
    "index_none":               {"de": "Keine",                 "en": "None"},
    "stats_occupancy":          {"de": "Auslastung",            "en": "Occupancy"},
    "stats_positions":          {"de": "Stellplätze",           "en": "Positions"},
    "stats_recent":             {"de": "Letzte Aktivitäten",    "en": "Recent activity"},
    "stats_no_activity":        {"de": "Noch keine Aktivitäten", "en": "No activity yet"},
    "stats_top_cars":           {"de": "Häufigste Fahrzeuge",   "en": "Top vehicles"},
    "stats_no_cars":            {"de": "Noch keine Einträge",   "en": "No entries yet"},
    "stats_action_create":      {"de": "Angelegt",              "en": "Created"},
    "stats_action_update":      {"de": "Geändert",              "en": "Updated"},
    "stats_action_delete":      {"de": "Gelöscht",              "en": "Deleted"},
    "stats_action_backup":      {"de": "Backup",                "en": "Backup"},

    # ── Wheelset list ───────────────────────────────────────────
    "wl_title":         {"de": "Radsätze",              "en": "Wheel Sets"},
    "wl_add":           {"de": "Radsatz anlegen",       "en": "Add wheel set"},
    "wl_customer":      {"de": "Kunde",                 "en": "Customer"},
    "wl_plate":         {"de": "Kennzeichen",           "en": "Licence Plate"},
    "wl_car":           {"de": "Fahrzeug",              "en": "Vehicle"},
    "wl_position":      {"de": "Position",              "en": "Position"},
    "wl_note":          {"de": "Notiz",                 "en": "Note"},
    "wl_updated":       {"de": "Geändert",              "en": "Updated"},
    "wl_actions":       {"de": "Aktionen",              "en": "Actions"},
    "wl_no_results":    {"de": "Keine Radsätze gefunden.", "en": "No wheel sets found."},
    "wl_edit":          {"de": "Bearbeiten",            "en": "Edit"},
    "wl_delete":        {"de": "Löschen",               "en": "Delete"},
    "wl_sort":          {"de": "Sortieren",             "en": "Sort"},
    "wl_sort_updated_desc":  {"de": "Zuletzt geändert ↓", "en": "Last updated ↓"},
    "wl_sort_updated_asc":   {"de": "Zuletzt geändert ↑", "en": "Last updated ↑"},
    "wl_sort_customer_asc":  {"de": "Kunde A–Z",          "en": "Customer A–Z"},
    "wl_sort_customer_desc": {"de": "Kunde Z–A",          "en": "Customer Z–A"},
    "wl_sort_plate_asc":     {"de": "Kennzeichen A–Z",    "en": "Plate A–Z"},
    "wl_sort_plate_desc":    {"de": "Kennzeichen Z–A",    "en": "Plate Z–A"},
    "wl_sort_position_asc":  {"de": "Position A–Z",       "en": "Position A–Z"},
    "wl_sort_position_desc": {"de": "Position Z–A",       "en": "Position Z–A"},
    "wl_filter":        {"de": "Filter",                "en": "Filter"},
    "wl_filter_all_pos":     {"de": "Alle Positionen",    "en": "All positions"},
    "wl_filter_all_season":  {"de": "Alle Saisons",       "en": "All seasons"},
    "wl_reset_filter":       {"de": "Filter zurücksetzen", "en": "Reset filters"},
    "wl_overdue_hint": {
        "de": "Reifenwechsel überfällig! "
              "Jan–Apr: Sommerreifen sollten bis Dezember abgeholt sein. "
              "Jul–Sep: Winterreifen sollten bis Juni abgeholt sein.",
        "en": "Tyre exchange overdue! "
              "Jan–Apr: summer tyres should have been collected by December. "
              "Jul–Sep: winter tyres should have been collected by June.",
    },

    # ── Wheelset form ───────────────────────────────────────────
    "wf_title_new":     {"de": "Neuer Radsatz",         "en": "New Wheel Set"},
    "wf_title_edit":    {"de": "Radsatz bearbeiten",    "en": "Edit Wheel Set"},
    "wf_customer":      {"de": "Kundenname",            "en": "Customer name"},
    "wf_plate":         {"de": "Kennzeichen",           "en": "Licence plate"},
    "wf_car":           {"de": "Fahrzeugtyp",           "en": "Vehicle type"},
    "wf_position":      {"de": "Lagerposition",         "en": "Storage position"},
    "wf_note":          {"de": "Notiz (optional)",      "en": "Note (optional)"},
    "wf_save":          {"de": "Speichern",             "en": "Save"},
    "wf_cancel":        {"de": "Abbrechen",             "en": "Cancel"},
    # Extended tire detail fields
    "wf_tire_details_section": {
        "de": "Reifendaten (optional)",
        "en": "Tire details (optional)",
    },
    "wf_tire_manufacturer": {
        "de": "Hersteller",
        "en": "Manufacturer",
    },
    "wf_tire_size": {
        "de": "Größe (z. B. 205/55 R16)",
        "en": "Size (e.g. 205/55 R16)",
    },
    "wf_tire_age": {
        "de": "Alter / DOT (z. B. 2021)",
        "en": "Age / DOT (e.g. 2021)",
    },
    "wf_season": {
        "de": "Saison",
        "en": "Season",
    },
    "wf_season_sommer": {"de": "Sommer",       "en": "Summer"},
    "wf_season_winter": {"de": "Winter",        "en": "Winter"},
    "wf_season_allwetter": {"de": "Allwetter",  "en": "All-season"},
    "wf_rim_type": {
        "de": "Felgenart",
        "en": "Rim type",
    },
    "wf_rim_stahl": {"de": "Stahlfelge",  "en": "Steel rim"},
    "wf_rim_alu":   {"de": "Alufelge",    "en": "Alloy rim"},
    "wf_exchange_note": {
        "de": "Hinweis für nächsten Wechsel (optional)",
        "en": "Note for next exchange (optional)",
    },

    # ── Licence plate formats ──────────────────────────────────
    "settings_plate_format": {"de": "Kennzeichen-Format", "en": "Licence plate format"},
    "settings_plate_format_hint": {
        "de": "Gilt für neue und geänderte Kennzeichen. Gespeicherte Einträge bleiben unverändert.",
        "en": "Applies to new and changed plates. Stored entries stay as they are.",
    },
    "plate_format_de":   {"de": "Deutschland",  "en": "Germany"},
    "plate_format_at":   {"de": "Österreich",   "en": "Austria"},
    "plate_format_ch":   {"de": "Schweiz",      "en": "Switzerland"},
    "plate_format_free": {"de": "Frei (jedes Kennzeichen)", "en": "Free (any plate)"},
    "invalid_plate_de": {
        "de": "Ungültiges Kennzeichen. Bitte deutsches Format verwenden, z. B. M AB 1234.",
        "en": "Invalid licence plate. Please use German format, e.g. M AB 1234.",
    },
    "invalid_plate_at": {
        "de": "Ungültiges Kennzeichen. Bitte österreichisches Format verwenden, z. B. W-12345A.",
        "en": "Invalid licence plate. Please use Austrian format, e.g. W-12345A.",
    },
    "invalid_plate_ch": {
        "de": "Ungültiges Kennzeichen. Bitte Schweizer Format verwenden, z. B. ZH 123456.",
        "en": "Invalid licence plate. Please use Swiss format, e.g. ZH 123456.",
    },
    "invalid_plate_free": {
        "de": "Ungültiges Kennzeichen. Erlaubt sind Buchstaben, Ziffern, Leerzeichen, - und .",
        "en": "Invalid licence plate. Use letters, digits, spaces, - and .",
    },
    "wf_plate_placeholder_de":   {"de": "z. B. B-TB 3005", "en": "e.g. B-TB 3005"},
    "wf_plate_placeholder_at":   {"de": "z. B. W-12345A",  "en": "e.g. W-12345A"},
    "wf_plate_placeholder_ch":   {"de": "z. B. ZH 123456", "en": "e.g. ZH 123456"},
    "wf_plate_placeholder_free": {"de": "Kennzeichen",     "en": "Licence plate"},
    "wf_plate_hint_de": {
        "de": "Format: ORT-KK 1234 — Beispiele: B-TB 3005, LOS-ZE 123, M-AB 1234 H",
        "en": "Format: ORT-KK 1234 — Examples: B-TB 3005, LOS-ZE 123, M-AB 1234 H",
    },
    "wf_plate_hint_at":   {"de": "Beispiele: W-12345A, GU-123AB", "en": "Examples: W-12345A, GU-123AB"},
    "wf_plate_hint_ch":   {"de": "Kanton und Nummer, z. B. ZH 123456", "en": "Canton and number, e.g. ZH 123456"},
    "wf_plate_hint_free": {"de": "Jedes Kennzeichen ist erlaubt.", "en": "Any plate is accepted."},
    "wf_plate_invalid_de": {
        "de": "Ungültiges deutsches Kennzeichen (z. B. B-TB 3005, LOS-ZE 123 H)",
        "en": "Invalid German licence plate (e.g. B-TB 3005, LOS-ZE 123 H)",
    },
    "wf_plate_invalid_at":   {"de": "Ungültiges österreichisches Kennzeichen", "en": "Invalid Austrian licence plate"},
    "wf_plate_invalid_ch":   {"de": "Ungültiges Schweizer Kennzeichen", "en": "Invalid Swiss licence plate"},
    "wf_plate_invalid_free": {"de": "Ungültige Zeichen im Kennzeichen", "en": "Invalid characters in the plate"},

    # ── Storage layout ─────────────────────────────────────────
    "layout_title": {"de": "Lagerstruktur", "en": "Storage layout"},
    "layout_intro": {
        "de": ("Ein Bereich ist z. B. eine Halle, ein Container oder ein Regal. "
               "Positionscode = Kürzel + Einheit + Seite + Ebene + Platz. "
               "Werte mit Komma trennen, Zahlenreihen als 1-8. Seiten dürfen leer bleiben."),
        "en": ("An area is e.g. a hall, a container or a rack. "
               "Position code = prefix + unit + side + level + slot. "
               "Separate values with commas, number ranges as 1-8. Sides may be empty."),
    },
    "layout_area":       {"de": "Bereich", "en": "Area"},
    "layout_name":       {"de": "Name", "en": "Name"},
    "layout_prefix":     {"de": "Kürzel", "en": "Prefix"},
    "layout_unit_label": {"de": "Überschrift je Einheit", "en": "Heading per unit"},
    "layout_units":      {"de": "Einheiten", "en": "Units"},
    "layout_sides":      {"de": "Seiten", "en": "Sides"},
    "layout_levels":     {"de": "Ebenen", "en": "Levels"},
    "layout_slots":      {"de": "Plätze", "en": "Slots"},
    "layout_add":        {"de": "Bereich hinzufügen", "en": "Add area"},
    "layout_remove":     {"de": "Bereich entfernen", "en": "Remove area"},
    "layout_save":       {"de": "Lagerstruktur speichern", "en": "Save layout"},
    "layout_reset":      {"de": "Auf Container + Garage zurücksetzen", "en": "Reset to container + garage"},
    "layout_reset_confirm": {
        "de": "Lagerstruktur auf den Standard zurücksetzen?",
        "en": "Reset the storage layout to the default?",
    },
    "layout_overrides_list": {
        "de": "Speichern ersetzt die individuelle Positionsliste.",
        "en": "Saving replaces the custom position list.",
    },
    "layout_saved": {"de": "Lagerstruktur gespeichert: {n} Positionen.", "en": "Layout saved: {n} positions."},
    "layout_occupied": {
        "de": "Nicht gespeichert. Diese belegten Positionen würden wegfallen: {positions}",
        "en": "Not saved. These occupied positions would disappear: {positions}",
    },
    "layout_no_area":        {"de": "Mindestens ein Bereich ist nötig.", "en": "At least one area is needed."},
    "layout_too_many_areas": {"de": "Höchstens {n} Bereiche.", "en": "At most {n} areas."},
    "layout_name_missing":   {"de": "Jeder Bereich braucht einen Namen.", "en": "Every area needs a name."},
    "layout_prefix_twice":   {"de": "Kürzel „{prefix}“ ist doppelt.", "en": "Prefix “{prefix}” is used twice."},
    "layout_part_missing":   {"de": "„{area}“: Einheiten, Ebenen und Plätze dürfen nicht leer sein.",
                              "en": "“{area}”: units, levels and slots must not be empty."},
    "layout_bad_chars":      {"de": "Unerlaubte Zeichen in „{value}“.", "en": "Characters not allowed in “{value}”."},
    "layout_bad_range":      {"de": "Ungültiger Zahlenbereich „{value}“.", "en": "Invalid number range “{value}”."},
    "layout_duplicate":      {"de": "Doppelter Wert oder Positionscode: {code}", "en": "Duplicate value or position code: {code}"},
    "layout_code_too_long":  {"de": "Positionscode zu lang (höchstens 20 Zeichen): {code}",
                              "en": "Position code too long (at most 20 characters): {code}"},
    "layout_too_big":        {"de": "Höchstens {n} Positionen.", "en": "At most {n} positions."},
    "wl_filter_only":        {"de": "Nur {name}", "en": "{name} only"},

    # ── Restore ────────────────────────────────────────────────
    "restore_title":  {"de": "Sicherung wiederherstellen", "en": "Restore backup"},
    "restore_button": {"de": "Wiederherstellen", "en": "Restore"},
    "restore_counts": {"de": "Die Sicherung enthält {backup} Radsätze, aktuell sind es {current}.",
                       "en": "The backup holds {backup} wheel sets, there are {current} now."},
    "restore_warning": {
        "de": "Alle Daten und Einstellungen werden auf den Stand der Sicherung gesetzt. Der jetzige Stand wird vorher gesichert.",
        "en": "All data and settings go back to the state of the backup. The current state is saved first.",
    },
    "restore_done": {"de": "Wiederhergestellt: {n} Radsätze.", "en": "Restored: {n} wheel sets."},
    "restore_failed": {"de": "Wiederherstellen fehlgeschlagen. Bitte erneut versuchen.", "en": "Restore failed. Please try again."},
    "restore_not_found": {"de": "Sicherung nicht gefunden.", "en": "Backup not found."},
    "restore_damaged": {"de": "Die Datei ist keine gültige Sicherung.", "en": "The file is not a valid backup."},
    "restore_too_new": {"de": "Die Sicherung stammt aus einer neueren Version. Bitte zuerst aktualisieren.",
                        "en": "The backup is from a newer version. Please update first."},
    "restore_safety_copies": {"de": "Sicherungen vor Änderungen", "en": "Copies made before changes"},

    # ── Second backup target ───────────────────────────────────
    "mirror_title": {"de": "Zweites Backup-Ziel", "en": "Second backup target"},
    "mirror_hint": {
        "de": "Jedes Backup wird zusätzlich in diesen Ordner kopiert, z. B. auf einen USB-Stick oder ein Netzlaufwerk. "
              "Unter Windows Netzlaufwerke als \\\\Server\\Freigabe angeben. Leer lassen zum Abschalten.",
        "en": "Every backup is also copied to this folder, e.g. a USB drive or a network share. "
              "On Windows give network shares as \\\\server\\share. Leave empty to switch off.",
    },
    "mirror_placeholder": {"de": "z. B. E:\\TSM-Backup oder /media/usb", "en": "e.g. E:\\TSM-Backup or /media/usb"},
    "mirror_failed": {"de": "Letzte Kopie fehlgeschlagen:", "en": "Last copy failed:"},
    "mirror_not_absolute": {"de": "Bitte einen vollständigen Pfad angeben.", "en": "Please enter a full path."},
    "mirror_missing": {"de": "Ordner nicht gefunden.", "en": "Folder not found."},
    "mirror_same": {"de": "Das ist der Ordner der App selbst. Bitte ein anderes Ziel wählen.",
                    "en": "That is the app's own folder. Please choose another target."},
    "mirror_read_only": {"de": "In diesen Ordner kann die App nicht schreiben.", "en": "The app cannot write to this folder."},

    # ── Import ─────────────────────────────────────────────────
    "import_title": {"de": "Import", "en": "Import"},
    "import_intro": {
        "de": "CSV oder Excel (.xlsx) mit den Spalten Kunde, Kennzeichen, Fahrzeug und Position. "
              "Weitere Spalten wie Notiz, Hersteller, Größe oder Saison sind optional. Es wird nur ergänzt, nichts überschrieben.",
        "en": "CSV or Excel (.xlsx) with the columns customer, licence plate, vehicle and position. "
              "Further columns like note, manufacturer, size or season are optional. Import only adds, it never overwrites.",
    },
    "import_check": {"de": "Datei prüfen", "en": "Check file"},
    "import_summary": {"de": "{n} Zeilen können importiert werden, {skipped} werden übersprungen.",
                       "en": "{n} rows can be imported, {skipped} will be skipped."},
    "import_apply": {"de": "{n} Radsätze importieren", "en": "Import {n} wheel sets"},
    "import_done": {"de": "{n} Radsätze importiert, {skipped} übersprungen.", "en": "{n} wheel sets imported, {skipped} skipped."},
    "import_ready": {"de": "Wird importiert", "en": "Will be imported"},
    "import_rejected": {"de": "Wird übersprungen", "en": "Will be skipped"},
    "import_line": {"de": "Zeile", "en": "Line"},
    "import_no_file": {"de": "Bitte eine Datei wählen.", "en": "Please choose a file."},
    "import_wrong_type": {"de": "Nur .csv und .xlsx werden gelesen.", "en": "Only .csv and .xlsx are read."},
    "import_unreadable": {"de": "Die Datei kann nicht gelesen werden.", "en": "The file cannot be read."},
    "import_no_header": {"de": "Keine Kopfzeile mit Kunde, Kennzeichen, Fahrzeug und Position gefunden.",
                         "en": "No heading row with customer, plate, vehicle and position found."},
    "import_too_big": {"de": "Höchstens {n} Zeilen und 5 MB.", "en": "At most {n} rows and 5 MB."},
    "import_expired": {"de": "Bitte die Datei erneut hochladen.", "en": "Please upload the file again."},
    "import_missing": {"de": "Pflichtangabe fehlt", "en": "Required value missing"},
    "import_bad_plate": {"de": "Kennzeichen ungültig", "en": "Invalid plate"},
    "import_unknown_position": {"de": "Position unbekannt", "en": "Unknown position"},
    "import_disabled_position": {"de": "Position gesperrt", "en": "Position disabled"},
    "import_occupied": {"de": "Position belegt", "en": "Position occupied"},

    # ── Storage slip ───────────────────────────────────────────
    "label_title": {"de": "Lagerzettel", "en": "Storage slip"},
    "label_print": {"de": "Drucken", "en": "Print"},
    "label_hint": {"de": "Der QR-Code öffnet den Eintrag auf einem Gerät im selben Netz.",
                   "en": "The QR code opens the entry on a device in the same network."},

    # ── Contact data and call list ─────────────────────────────
    "contact_title": {"de": "Kontaktdaten und Anrufliste", "en": "Contact data and call list"},
    "contact_enable": {"de": "Telefon und E-Mail erfassen", "en": "Record phone and e-mail"},
    "contact_hint": {
        "de": "Beide Felder sind freiwillig. Kontaktdaten sind personenbezogene Daten: nur mit Einverständnis erfassen. "
              "Ausschalten blendet sie aus, gespeicherte Werte bleiben erhalten.",
        "en": "Both fields are optional. Contact data is personal data: record it only with consent. "
              "Switching off hides it; stored values are kept.",
    },
    "contact_phone": {"de": "Telefon", "en": "Phone"},
    "contact_email": {"de": "E-Mail", "en": "E-mail"},
    "contact_optional": {"de": "freiwillig", "en": "optional"},
    "nav_call_list": {"de": "Anrufliste", "en": "Call list"},
    "call_title": {"de": "Anrufliste Saisonwechsel", "en": "Season call list"},
    "call_intro": {"de": "Eingelagerte Radsätze, die als Nächstes montiert werden. Einträge ohne Saison stehen immer mit dabei.",
                   "en": "Stored wheel sets that are mounted next. Entries without a season are always included."},
    "call_empty": {"de": "Keine Einträge für diese Saison.", "en": "No entries for this season."},

    # ── Delete confirmation ──────────────────────────────────────
    "del_title":        {"de": "Radsatz löschen",       "en": "Delete Wheel Set"},
    "del_warning": {
        "de": "Diese Aktion kann nicht rückgängig gemacht werden.",
        "en": "This action cannot be undone.",
    },
    "del_confirm_label": {
        "de": "Kennzeichen zur Bestätigung eingeben:",
        "en": "Enter licence plate to confirm:",
    },
    "del_btn":          {"de": "Endgültig löschen",     "en": "Delete permanently"},
    "del_cancel":       {"de": "Abbrechen",             "en": "Cancel"},

    # ── Positions page ───────────────────────────────────────────
    "pos_title":        {"de": "Lagerplätze",           "en": "Storage Positions"},
    "pos_free":         {"de": "Freie Plätze",          "en": "Free positions"},
    "pos_next":         {"de": "Nächste freie Position", "en": "Next free position"},
    "pos_disabled":     {"de": "Gesperrt",              "en": "Disabled"},
    "pos_none_free":    {"de": "Keine freien Plätze",   "en": "No free positions"},

    # ── Backups page ─────────────────────────────────────────────
    "bk_title":         {"de": "Backups",               "en": "Backups"},
    "bk_export_csv":    {"de": "CSV exportieren",       "en": "Export CSV"},
    "bk_name":          {"de": "Dateiname",             "en": "File name"},
    "bk_size":          {"de": "Größe",                 "en": "Size"},
    "bk_date":          {"de": "Datum",                 "en": "Date"},
    "bk_type":          {"de": "Typ",                   "en": "Type"},
    "bk_download":      {"de": "Download",              "en": "Download"},
    "bk_print":         {"de": "Inventur drucken",      "en": "Print Inventory"},
    "bk_files":         {"de": "Dateien",               "en": "Files"},
    "bk_no_backups":    {"de": "Keine Backups vorhanden.", "en": "No backups available."},

    # ── Settings positions page ──────────────────────────────────
    "sp_title":           {"de": "Positionen verwalten",      "en": "Manage Positions"},
    "sp_back":            {"de": "Zurück",                    "en": "Back"},
    "sp_custom_active":   {"de": "Individuelle Positionen aktiv.", "en": "Custom positions active."},
    "sp_custom_desc":     {
        "de": "Es werden benutzerdefinierte Positionen verwendet ({n} Stück).",
        "en": "Custom positions are in use ({n} total).",
    },
    "sp_default_active":  {"de": "Standard-Positionen aktiv.", "en": "Default positions active."},
    "sp_default_desc": {
        "de": "Die Positionen ergeben sich aus der Lagerstruktur ({n} Stück).",
        "en": "Positions come from the storage layout ({n} total).",
    },
    "sp_editor_title":    {"de": "Positionsliste bearbeiten",  "en": "Edit Position List"},
    "sp_editor_hint": {
        "de": (
            "Eine Position pro Zeile. "
            "Die Reihenfolge hier bestimmt die Sortierung überall in der Anwendung."
        ),
        "en": "One position per line. The order here determines the sort order throughout the application.",
    },
    "sp_save":            {"de": "Positionen speichern",       "en": "Save positions"},
    "sp_sort":            {"de": "Alphabetisch sortieren",     "en": "Sort alphabetically"},
    "sp_reset_title":     {"de": "Zurücksetzen",               "en": "Reset"},
    "sp_reset_desc": {
        "de": "Verwirft die eigene Liste und nimmt wieder die Positionen der Lagerstruktur.",
        "en": "Discards the custom list and uses the positions of the storage layout again.",
    },
    "sp_reset_confirm": {
        "de": "Wirklich auf Standard zurücksetzen? Eigene Positionen gehen verloren.",
        "en": "Really reset to defaults? Custom positions will be lost.",
    },
    "sp_reset_btn":       {"de": "Auf Standard zurücksetzen", "en": "Reset to defaults"},
    "sp_tips_title":      {"de": "Tipps",                      "en": "Tips"},
    "sp_tip1":            {"de": "Jede Zeile = eine Position", "en": "One line = one position"},
    "sp_tip2":            {"de": "Leere Zeilen werden ignoriert", "en": "Empty lines are ignored"},
    "sp_tip3":            {
        "de": "Die Reihenfolge bestimmt die Vorschlagspriorität",
        "en": "The order determines suggestion priority",
    },
    "sp_tip4": {
        "de": "Bestehende Radsätze behalten ihre Position auch wenn sie hier entfernt wird",
        "en": "Existing wheel sets keep their position even if removed here",
    },

    # ── Splash / idle ─────────────────────────────────────────────
    "splash_loading":   {"de": "Datenbank wird geladen …", "en": "Loading database …"},

    # ── Tire details / seasonal settings ─────────────────────────
    "settings_tire_details_title": {
        "de": "Erweiterte Reifendaten",
        "en": "Extended Tire Details",
    },
    "settings_enable_tire_details": {
        "de": "Erweiterte Reifendaten erfassen",
        "en": "Capture extended tire details",
    },
    "settings_enable_tire_details_hint": {
        "de": "Aktiviert zusätzliche Felder: Reifentyp (Hersteller, Größe, "
              "Alter), Saison, Felgenart und Wechselhinweis.",
        "en": "Enables additional fields: tyre type (manufacturer, size, "
              "age), season, rim type and exchange note.",
    },
    "settings_enable_seasonal_tracking": {
        "de": "Saisonale Radverwaltung",
        "en": "Seasonal wheel tracking",
    },
    "settings_enable_seasonal_tracking_hint": {
        "de": "Erlaubt mehrere Radsätze pro Kunde und erfasst "
              "Rad-Wechsel mit Historie und Statistiken. "
              "Erfordert 'Erweiterte Reifendaten'.",
        "en": "Allows multiple wheel sets per customer and tracks "
              "wheel exchanges with history and stats. "
              "Requires 'Extended Tire Details'.",
    },
    "idle_hint": {
        "de": "Maus bewegen oder Taste drücken zum Fortfahren …",
        "en": "Move the mouse or press a key to continue …",
    },

    # ── Visible fields / customizable columns ─────────────────────
    "settings_visible_fields_title": {
        "de": "Sichtbare Felder",
        "en": "Visible Fields",
    },
    "settings_visible_fields_hint": {
        "de": "Wähle einzelne optionale Felder aus, die in der Übersicht und "
              "im Formular angezeigt werden — ohne alle erweiterten Reifendaten aktivieren zu müssen.",
        "en": "Select individual optional fields to display in the overview and "
              "form — without enabling all extended tire details.",
    },
    "field_tire_manufacturer":  {"de": "Reifenhersteller",          "en": "Tire manufacturer"},
    "field_tire_size":          {"de": "Reifengröße",               "en": "Tire size"},
    "field_tire_age":           {"de": "Reifenalter / DOT",         "en": "Tire age / DOT"},
    "field_season":             {"de": "Saison",                    "en": "Season"},
    "field_rim_type":           {"de": "Felgenart",                 "en": "Rim type"},
    "field_exchange_note":      {"de": "Wechselhinweis",            "en": "Exchange note"},

    # ── Tire renewal ───────────────────────────────────────────────
    "wf_tires_need_renewal": {
        "de": "Reifen erneuerungsbedürftig",
        "en": "Tires need renewal",
    },
    "wf_tires_need_renewal_hint": {
        "de": "Markiert diesen Radsatz als erneuerungsbedürftig (sichtbar in der Übersicht).",
        "en": "Marks this wheel set as needing tire renewal (visible in the overview).",
    },
    "wl_renewal_badge": {
        "de": "Erneuerung nötig",
        "en": "Renewal needed",
    },
    "wl_filter_renewal":        {"de": "Erneuerung nötig",     "en": "Renewal needed"},

    # ── Update banner ─────────────────────────────────────────────
    "banner_new_version":   {"de": "Neue Version",          "en": "New version"},
    "banner_available":     {"de": "verfügbar!",            "en": "available!"},
    "banner_release_page":  {"de": "Release-Seite",         "en": "Release page"},
    "banner_to_settings":   {"de": "Einstellungen",         "en": "Settings"},
}


# ── Public API ────────────────────────────────────────────────────────────────

def get_locale() -> str:
    """Return the active locale for the current request (falls back to default)."""
    if has_request_context():
        locale = getattr(g, "_tsm_locale", None)
        if locale in SUPPORTED_LOCALES:
            return locale
    return DEFAULT_LOCALE


def gettext(key: str, **kwargs) -> str:
    """Translate *key* into the current locale.

    Supports simple ``{placeholder}`` substitution via kwargs:
        gettext("positions_saved", n=5)
    """
    locale = get_locale()
    entry = _CATALOGUE.get(key)
    if entry is None:
        return key  # unknown key — return as-is so nothing breaks
    text = entry.get(locale) or entry.get(DEFAULT_LOCALE) or key
    if kwargs:
        try:
            text = text.format(**kwargs)
        except KeyError:
            pass
    return text


# Convenient alias matching Flask-Babel / standard gettext convention
_ = gettext
