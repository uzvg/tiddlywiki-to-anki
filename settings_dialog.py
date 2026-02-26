# -*- coding: utf-8 -*-
"""
设置对话框
- 配置 wiki 路径
- 检查 tiddlywiki 命令是否可用
- 检查 tiddlywiki.info 是否存在
"""

import os
import shutil
import subprocess

from aqt.qt import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QFileDialog, QDialogButtonBox, QGroupBox,
    QFormLayout, Qt
)
from aqt.utils import showInfo, showWarning

from . import config


class SettingsDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("TW Sync 设置")
        self.setMinimumWidth(520)
        self._cfg = config.get()
        self._build_ui()
        self._load_values()

    # ------------------------------------------------------------------ UI --

    def _build_ui(self):
        layout = QVBoxLayout(self)

        # ── Wiki 路径 ──────────────────────────────────────────────────────
        grp_wiki = QGroupBox("TiddlyWiki 配置")
        form = QFormLayout(grp_wiki)

        self.wiki_path_edit = QLineEdit()
        self.wiki_path_edit.setPlaceholderText("选择包含 tiddlywiki.info 的目录")

        btn_browse = QPushButton("浏览…")
        btn_browse.clicked.connect(self._browse_wiki_path)

        path_row = QHBoxLayout()
        path_row.addWidget(self.wiki_path_edit)
        path_row.addWidget(btn_browse)
        form.addRow("Wiki 目录：", path_row)

        layout.addWidget(grp_wiki)

        # ── 检查按钮 ───────────────────────────────────────────────────────
        grp_check = QGroupBox("环境检查")
        check_layout = QVBoxLayout(grp_check)

        btn_check_cmd = QPushButton("检查 tiddlywiki 命令")
        btn_check_cmd.clicked.connect(self._check_tiddlywiki_cmd)

        btn_check_wiki = QPushButton("检查 Wiki 路径")
        btn_check_wiki.clicked.connect(self._check_wiki_path)

        check_layout.addWidget(btn_check_cmd)
        check_layout.addWidget(btn_check_wiki)
        layout.addWidget(grp_check)

        # ── 确认 / 取消 ────────────────────────────────────────────────────
        btn_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok |
            QDialogButtonBox.StandardButton.Cancel
        )
        btn_box.accepted.connect(self._save_and_close)
        btn_box.rejected.connect(self.reject)
        layout.addWidget(btn_box)

    # --------------------------------------------------------------- Slots --

    def _load_values(self):
        self.wiki_path_edit.setText(self._cfg.get("wiki_path", ""))

    def _browse_wiki_path(self):
        path = QFileDialog.getExistingDirectory(
            self, "选择 Wiki 目录", self.wiki_path_edit.text()
        )
        if path:
            self.wiki_path_edit.setText(path)

    def _check_tiddlywiki_cmd(self):
        """检查 tiddlywiki 命令是否在 PATH 中可执行"""
        if shutil.which("tiddlywiki") is not None:
            showInfo("✅ tiddlywiki 命令可用。")
        else:
            showWarning(
                "❌ 未找到 tiddlywiki 命令。\n\n"
                "请确认已通过 npm 全局安装：\n"
                "    npm install -g tiddlywiki"
            )

    def _check_wiki_path(self):
        """检查 wiki 路径是否存在且含有 tiddlywiki.info"""
        path = self.wiki_path_edit.text().strip()
        if not path:
            showWarning("❌ Wiki 路径为空，请先填写或选择目录。")
            return
        if not os.path.isdir(path):
            showWarning(f"❌ 目录不存在：\n{path}")
            return
        info_file = os.path.join(path, "tiddlywiki.info")
        if not os.path.isfile(info_file):
            showWarning(
                f"❌ 目录中未找到 tiddlywiki.info：\n{path}\n\n"
                "请确认这是一个有效的 TiddlyWiki wiki 目录。"
            )
            return
        showInfo(f"✅ Wiki 路径有效：\n{path}")

    def _save_and_close(self):
        self._cfg["wiki_path"] = self.wiki_path_edit.text().strip()
        config.save(self._cfg)
        self.accept()
