from __future__ import annotations

from PySide6.QtGui import QFont, QFontDatabase

from ..i18n import is_rtl

_DARK = False

_LIGHT = {
    "window_top": "#F7F7F7",
    "window_mid": "#F2F3F5",
    "window_bottom": "#E9EDF2",
    "dialog_bg": "#F3F3F3",
    "text": "#1B1B1B",
    "muted": "#5F5F5F",
    "hint": "#6E6E6E",
    "title": "#1B1B1B",
    "sub": "#5F5F5F",
    "card_title": "#5F5F5F",
    "card_bg": "#FFFFFF",
    "card_border": "#E3E3E3",
    "btn_bg": "#FDFDFD",
    "btn_border": "#D6D6D6",
    "btn_border2": "#C6C6C6",
    "btn_text": "#1B1B1B",
    "btn_hover": "#F4F4F4",
    "btn_pressed": "#EDEDED",
    "btn_pressed_text": "#5C5C5C",
    "btn_disabled_text": "#9C9C9C",
    "btn_disabled_bg": "#F7F7F7",
    "btn_disabled_border": "#E6E6E6",
    "primary": "#0067C0",
    "primary_border": "#0060B1",
    "primary_text": "#FFFFFF",
    "primary_hover": "#1874C4",
    "primary_pressed": "#005A9E",
    "primary_disabled_bg": "#C9DCEC",
    "primary_disabled_border": "#C9DCEC",
    "primary_disabled_text": "#F5F9FD",
    "danger": "#C42B1C",
    "danger_border": "#E6C3BE",
    "danger_hover": "#FDF3F2",
    "danger_pressed": "#F8E8E6",
    "table_bg": "#FFFFFF",
    "table_border": "#E3E3E3",
    "grid": "#F2F2F2",
    "sel_bg": "#E5F1FB",
    "sel_text": "#1B1B1B",
    "alt_bg": "#FAFAFA",
    "header_bg": "#F9F9F9",
    "header_border": "#EAEAEA",
    "header_text": "#4A4A4A",
    "tab_pane": "#FFFFFF",
    "tab_text": "#5F5F5F",
    "tab_sel": "#1B1B1B",
    "tab_hover_bg": "#EDEDED",
    "input_bg": "#FFFFFF",
    "input_border": "#D6D6D6",
    "input_border2": "#B9B9B9",
    "input_hover": "#FBFBFB",
    "combo_view_bg": "#FFFFFF",
    "combo_view_border": "#E3E3E3",
    "log_bg": "#0C0C0C",
    "log_text": "#D4D4D4",
    "log_border": "#E3E3E3",
    "browser_bg": "#FFFFFF",
    "group_bg": "#FFFFFF",
    "group_border": "#E3E3E3",
    "group_title": "#3C3C3C",
    "status_text": "#5F5F5F",
    "tooltip_bg": "#2B2B2B",
    "tooltip_text": "#F5F5F5",
    "tooltip_border": "#1F1F1F",
    "scroll": "#C6C6C6",
    "scroll_hover": "#A8A8A8",
    "check_border": "#B9B9B9",
    "check_bg": "#FFFFFF",
    "check_checked": "#0067C0",
    "accent": "#0067C0",
    "underline": "#0067C0",
}

_DARK_PALETTE = {
    "window_top": "#1D1D1D",
    "window_mid": "#191919",
    "window_bottom": "#141414",
    "dialog_bg": "#202020",
    "text": "#F2F2F2",
    "muted": "#B0B0B0",
    "hint": "#9E9E9E",
    "title": "#FFFFFF",
    "sub": "#B0B0B0",
    "card_title": "#A9A9A9",
    "card_bg": "#2A2A2A",
    "card_border": "#3A3A3A",
    "btn_bg": "#2D2D2D",
    "btn_border": "#454545",
    "btn_border2": "#3A3A3A",
    "btn_text": "#F0F0F0",
    "btn_hover": "#383838",
    "btn_pressed": "#252525",
    "btn_pressed_text": "#CFCFCF",
    "btn_disabled_text": "#7A7A7A",
    "btn_disabled_bg": "#262626",
    "btn_disabled_border": "#363636",
    "primary": "#4CC2FF",
    "primary_border": "#4CC2FF",
    "primary_text": "#003A5C",
    "primary_hover": "#66CDFF",
    "primary_pressed": "#3BB3EF",
    "primary_disabled_bg": "#2F4A57",
    "primary_disabled_border": "#2F4A57",
    "primary_disabled_text": "#90A4AE",
    "danger": "#FF99A4",
    "danger_border": "#5A3036",
    "danger_hover": "#3A2226",
    "danger_pressed": "#2E1A1D",
    "table_bg": "#232323",
    "table_border": "#3A3A3A",
    "grid": "#2E2E2E",
    "sel_bg": "#0F4C75",
    "sel_text": "#FFFFFF",
    "alt_bg": "#262626",
    "header_bg": "#2B2B2B",
    "header_border": "#3A3A3A",
    "header_text": "#C9C9C9",
    "tab_pane": "#232323",
    "tab_text": "#A9A9A9",
    "tab_sel": "#FFFFFF",
    "tab_hover_bg": "#2E2E2E",
    "input_bg": "#1E1E1E",
    "input_border": "#4A4A4A",
    "input_border2": "#3A3A3A",
    "input_hover": "#242424",
    "combo_view_bg": "#262626",
    "combo_view_border": "#3A3A3A",
    "log_bg": "#101010",
    "log_text": "#D4D4D4",
    "log_border": "#3A3A3A",
    "browser_bg": "#232323",
    "group_bg": "#262626",
    "group_border": "#3A3A3A",
    "group_title": "#DADADA",
    "status_text": "#B0B0B0",
    "tooltip_bg": "#333333",
    "tooltip_text": "#FFFFFF",
    "tooltip_border": "#555555",
    "scroll": "#5A5A5A",
    "scroll_hover": "#787878",
    "check_border": "#5A5A5A",
    "check_bg": "#1E1E1E",
    "check_checked": "#4CC2FF",
    "accent": "#4CC2FF",
    "underline": "#4CC2FF",
}

_TEMPLATE = """
QMainWindow {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                stop:0 @window_top@, stop:0.55 @window_mid@, stop:1 @window_bottom@);
}
QDialog { background: @dialog_bg@; }
QWidget { color: @text@; }

QLabel#PageTitle { font-size: 24px; font-weight: 600; color: @title@; }
QLabel#PageSub { color: @sub@; font-size: 12px; }
QLabel#CardTitle { color: @card_title@; font-size: 12px; }
QLabel#CardValue { font-size: 26px; font-weight: 600; color: @title@; }
QLabel#Hint { color: @hint@; font-size: 11px; }

QFrame#Card {
    background: @card_bg@;
    border: 1px solid @card_border@;
    border-radius: 8px;
}

QPushButton {
    background: @btn_bg@;
    border: 1px solid @btn_border@;
    border-bottom-color: @btn_border2@;
    border-radius: 4px;
    padding: 6px 14px;
    min-height: 22px;
    color: @btn_text@;
}
QPushButton:hover { background: @btn_hover@; }
QPushButton:pressed { background: @btn_pressed@; color: @btn_pressed_text@; }
QPushButton:disabled { color: @btn_disabled_text@; background: @btn_disabled_bg@; border-color: @btn_disabled_border@; }
QPushButton#Primary {
    background: @primary@;
    border: 1px solid @primary_border@;
    color: @primary_text@;
    font-weight: 600;
}
QPushButton#Primary:hover { background: @primary_hover@; }
QPushButton#Primary:pressed { background: @primary_pressed@; }
QPushButton#Primary:disabled { background: @primary_disabled_bg@; border-color: @primary_disabled_border@; color: @primary_disabled_text@; }
QPushButton#Danger { color: @danger@; border-color: @danger_border@; }
QPushButton#Danger:hover { background: @danger_hover@; }
QPushButton#Danger:pressed { background: @danger_pressed@; }

QTableWidget {
    background: @table_bg@;
    border: 1px solid @table_border@;
    border-radius: 6px;
    gridline-color: @grid@;
    selection-background-color: @sel_bg@;
    selection-color: @sel_text@;
    alternate-background-color: @alt_bg@;
}
QTableWidget::item { padding: 5px 8px; }
QHeaderView { background: @header_bg@; border: none; }
QHeaderView::section {
    background: @header_bg@;
    border: none;
    border-bottom: 1px solid @header_border@;
    padding: 8px 6px;
    font-weight: 600;
    color: @header_text@;
}
QTableCornerButton::section { background: @header_bg@; border: none; }

QTabWidget::pane {
    border: 1px solid @card_border@;
    border-radius: 8px;
    background: @tab_pane@;
}
QTabBar::tab {
    background: transparent;
    padding: 8px 18px;
    border: none;
    border-bottom: 2px solid transparent;
    color: @tab_text@;
    font-weight: 600;
}
QTabBar::tab:hover { background: @tab_hover_bg@; border-top-left-radius: 4px; border-top-right-radius: 4px; }
QTabBar::tab:selected { color: @tab_sel@; border-bottom: 2px solid @underline@; }

QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox, QTimeEdit {
    background: @input_bg@;
    border: 1px solid @input_border@;
    border-bottom-color: @input_border2@;
    border-radius: 4px;
    padding: 5px 9px;
    min-height: 22px;
    selection-background-color: @primary@;
    selection-color: @primary_text@;
}
QLineEdit:hover, QSpinBox:hover, QDoubleSpinBox:hover, QComboBox:hover, QTimeEdit:hover {
    background: @input_hover@;
}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus, QTimeEdit:focus {
    border: 1px solid @underline@;
    border-bottom: 2px solid @underline@;
}
QComboBox::drop-down { border: none; width: 26px; }
QComboBox QAbstractItemView {
    background: @combo_view_bg@;
    border: 1px solid @combo_view_border@;
    border-radius: 6px;
    selection-background-color: @sel_bg@;
    selection-color: @sel_text@;
    outline: none;
}
QSpinBox::up-button, QSpinBox::down-button,
QDoubleSpinBox::up-button, QDoubleSpinBox::down-button,
QTimeEdit::up-button, QTimeEdit::down-button { width: 18px; border: none; background: transparent; }

QCheckBox { spacing: 8px; }
QCheckBox::indicator {
    width: 16px; height: 16px;
    border: 1px solid @check_border@;
    border-radius: 3px;
    background: @check_bg@;
}
QCheckBox::indicator:checked { background: @check_checked@; border-color: @check_checked@; }
QCheckBox::indicator:disabled { border-color: @btn_disabled_border@; background: @btn_disabled_bg@; }

QPlainTextEdit#LogView {
    font-family: "Cascadia Mono", "Consolas", "Courier New", monospace;
    font-size: 12px;
    background: @log_bg@;
    color: @log_text@;
    border: 1px solid @log_border@;
    border-radius: 8px;
    padding: 8px;
}

QTextBrowser {
    background: @browser_bg@;
    border: 1px solid @card_border@;
    border-radius: 8px;
    padding: 6px;
}

QGroupBox {
    border: 1px solid @group_border@;
    border-radius: 8px;
    margin-top: 12px;
    padding-top: 8px;
    font-weight: 600;
    color: @group_title@;
    background: @group_bg@;
}
QGroupBox::title { subcontrol-origin: margin; left: 14px; padding: 0 4px; }

QStatusBar { background: transparent; color: @status_text@; }
QToolTip {
    background: @tooltip_bg@;
    color: @tooltip_text@;
    border: 1px solid @tooltip_border@;
    padding: 4px 8px;
}

QMenu {
    background: @combo_view_bg@;
    color: @text@;
    border: 1px solid @combo_view_border@;
    border-radius: 6px;
    padding: 4px;
}
QMenu::item {
    padding: 6px 26px 6px 22px;
    border-radius: 4px;
    background: transparent;
    color: @text@;
}
QMenu::item:selected { background: @sel_bg@; color: @sel_text@; }
QMenu::item:disabled { color: @btn_disabled_text@; background: transparent; }
QMenu::separator {
    height: 1px;
    background: @header_border@;
    margin: 4px 10px;
}

QScrollBar:vertical { background: transparent; width: 10px; margin: 2px; }
QScrollBar::handle:vertical { background: @scroll@; border-radius: 4px; min-height: 28px; }
QScrollBar::handle:vertical:hover { background: @scroll_hover@; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar:horizontal { background: transparent; height: 10px; margin: 2px; }
QScrollBar::handle:horizontal { background: @scroll@; border-radius: 4px; min-width: 28px; }
QScrollBar::handle:horizontal:hover { background: @scroll_hover@; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }
"""


def set_theme(dark: bool) -> None:
    global _DARK
    _DARK = bool(dark)


def is_dark() -> bool:
    return _DARK


def _render() -> str:
    palette = _DARK_PALETTE if _DARK else _LIGHT
    css = _TEMPLATE
    for key, value in palette.items():
        css = css.replace(f"@{key}@", value)
    return css


def apply_theme(app) -> None:
    families = set(QFontDatabase.families())
    if is_rtl():
        family = "Tahoma"
        for candidate in ("Vazirmatn", "Vazir", "IRANSans", "Tahoma"):
            if candidate in families:
                family = candidate
                break
    else:
        family = "Segoe UI"
        for candidate in ("Segoe UI Variable Text", "Segoe UI Variable", "Segoe UI"):
            if candidate in families:
                family = candidate
                break
    app.setFont(QFont(family, 10))
    app.setStyleSheet(_render())


def status_colors() -> dict:
    if _DARK:
        return {
            "connected": "#6CCB5F",
            "connecting": "#FCE100",
            "error": "#FF99A4",
            "stopped": "#9D9D9D",
        }
    return {
        "connected": "#0F7B0F",
        "connecting": "#9D5D00",
        "error": "#C42B1C",
        "stopped": "#616161",
    }


def level_colors() -> dict:
    if _DARK:
        return {
            "info": "#C9C9C9",
            "success": "#6CCB5F",
            "warning": "#FCE100",
            "error": "#FF99A4",
        }
    return {
        "info": "#4B5563",
        "success": "#0F7B0F",
        "warning": "#9D5D00",
        "error": "#C42B1C",
    }


def accent_color() -> str:
    return "#4CC2FF" if _DARK else "#0067C0"
