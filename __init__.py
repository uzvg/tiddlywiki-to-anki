# -*- coding: utf-8 -*-
"""
TiddlyWiki → Anki 单向同步插件
触发方式：菜单按钮 或 Ctrl+Shift+S
"""

from aqt import mw
from aqt.utils import showInfo, showWarning, askUser, tooltip
from aqt.qt import QAction, QKeySequence
from PyQt6.QtWidgets import QDialog
from . import config
from . import sync


def on_sync_triggered():
    """同步入口"""
    sync.run_sync(mw)


def on_open_settings():
    """打开设置界面"""
    from .settings_dialog import SettingsDialog
    dlg = SettingsDialog(mw)
    dlg.exec()


def setup_menu():
    """在 Anki 菜单栏添加 TW Sync 菜单"""
    menu = mw.form.menubar.addMenu("TW Sync")

    action_sync = QAction("立即同步 (Ctrl+Shift+S)", mw)
    action_sync.setShortcut(QKeySequence("Ctrl+Shift+S"))
    action_sync.triggered.connect(on_sync_triggered)
    menu.addAction(action_sync)

    action_settings = QAction("设置...", mw)
    action_settings.triggered.connect(on_open_settings)
    menu.addAction(action_settings)


setup_menu()
