# -*- coding: utf-8 -*-
"""
配置读写模块
使用 Anki 内置的 addonManager 持久化配置
"""

from aqt import mw

DEFAULTS = {
    "wiki_path": "",  # TiddlyWiki wiki 根目录（含 tiddlywiki.info）
}


def get() -> dict:
    cfg = mw.addonManager.getConfig(__name__.split(".")[0])
    if cfg is None:
        return DEFAULTS.copy()
    # 补全缺失键
    merged = DEFAULTS.copy()
    merged.update(cfg)
    return merged


def save(cfg: dict):
    mw.addonManager.writeConfig(__name__.split(".")[0], cfg)
