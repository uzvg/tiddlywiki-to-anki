# -*- coding: utf-8 -*-
"""
核心同步模块

流程：
  Step 1  执行 tiddlywiki --build flashcards-index 生成 cards.json
  Step 2  读取并校验 cards.json，构建 json_index
  Step 3  从 Anki 构建 anki_index（以 TW_ID 为键）
  Step 4  执行同步算法（更新 → 新建 → 删除）
  Step 5  输出同步摘要
"""

import json
import os
import subprocess
import shutil

from aqt.utils import showWarning, showInfo, askUser, tooltip
import anki.notes

from . import config

# ── 常量 ────────────────────────────────────────────────────────────────────
TW_ID_FIELD = "TW_ID"
JSON_FILENAME = "cards.json"
DELETE_WARN_ABSOLUTE = 80       # 绝对数量阈值
DELETE_WARN_RATIO = 0.8         # 相对比例阈值


# ============================================================================
# 公开入口
# ============================================================================

def run_sync(mw):
    cfg = config.get()
    wiki_path = cfg.get("wiki_path", "").strip()

    # ── 前置检查 ─────────────────────────────────────────────────────────────
    if not wiki_path:
        showWarning("请先在「TW Sync → 设置」中配置 Wiki 目录。")
        return

    if not _preflight_check(wiki_path):
        return

    # ── Step 1：生成 JSON ────────────────────────────────────────────────────
    json_path = os.path.join(wiki_path, "output", JSON_FILENAME)
    if not _build_json(wiki_path, json_path):
        return

    # ── Step 2：读取并校验 JSON ──────────────────────────────────────────────
    json_index = _load_json(json_path)
    if json_index is None:
        return

    # ── Step 3：构建 Anki 索引 ───────────────────────────────────────────────
    anki_index = _build_anki_index(mw)

    # ── Step 4：同步 ─────────────────────────────────────────────────────────
    result = _do_sync(mw, json_index, anki_index)
    if result is None:
        return  # 用户取消或发生终止性错误

    # ── Step 5：摘要 ─────────────────────────────────────────────────────────
    _show_summary(result)
    mw.col.save()
    mw.reset()


# ============================================================================
# Step 1：前置检查
# ============================================================================

def _preflight_check(wiki_path: str) -> bool:
    """检查 tiddlywiki 命令与 wiki 路径"""
    if shutil.which("tiddlywiki") is None:
        showWarning(
            "❌ 未找到 tiddlywiki 命令。\n\n"
            "请确认已通过 npm 全局安装：\n"
            "    npm install -g tiddlywiki"
        )
        return False

    if not os.path.isdir(wiki_path):
        showWarning(f"❌ Wiki 目录不存在：\n{wiki_path}")
        return False

    info_file = os.path.join(wiki_path, "tiddlywiki.info")
    if not os.path.isfile(info_file):
        showWarning(
            f"❌ 未找到 tiddlywiki.info：\n{wiki_path}\n\n"
            "请确认这是有效的 TiddlyWiki wiki 目录。"
        )
        return False

    return True


# ============================================================================
# Step 1：生成 JSON
# ============================================================================

def _build_json(wiki_path: str, json_path: str) -> bool:
    """执行 tiddlywiki --build flashcards-index"""
    try:
        result = subprocess.run(
            ["tiddlywiki", wiki_path, "--build", "flashcards-index"],
            capture_output=True,
            text=True,
            timeout=60,
        )
    except subprocess.TimeoutExpired:
        showWarning("❌ tiddlywiki 构建超时（60s），同步终止。")
        return False
    except Exception as e:
        showWarning(f"❌ 执行 tiddlywiki 命令失败：\n{e}")
        return False

    if result.returncode != 0:
        stderr = result.stderr.strip() or result.stdout.strip()
        showWarning(
            f"❌ tiddlywiki --build flashcards-index 执行失败：\n\n{stderr}"
        )
        return False

    if not os.path.isfile(json_path):
        showWarning(
            f"❌ 构建命令执行成功，但未找到输出文件：\n{json_path}\n\n"
            "请检查 tiddlywiki.info 中的 flashcards-index 构建目标配置。"
        )
        return False

    return True


# ============================================================================
# Step 2：读取并校验 JSON
# ============================================================================

def _load_json(json_path: str) -> dict | None:
    """读取 cards.json，返回 json_index（{tw_id: note_data}）"""
    try:
        with open(json_path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except json.JSONDecodeError as e:
        showWarning(f"❌ cards.json 解析失败，JSON 格式不合法：\n{e}")
        return None
    except Exception as e:
        showWarning(f"❌ 读取 cards.json 失败：\n{e}")
        return None

    # 基本结构校验
    if not isinstance(data, dict):
        showWarning("❌ cards.json 结构不合法：根节点应为对象。")
        return None

    if "notes" not in data:
        showWarning("❌ cards.json 缺少 'notes' 字段，拒绝同步。")
        return None

    json_index = data["notes"]
    if not isinstance(json_index, dict):
        showWarning("❌ cards.json 中 'notes' 应为对象，拒绝同步。")
        return None

    return json_index


# ============================================================================
# Step 3：构建 Anki 索引
# ============================================================================

def _build_anki_index(mw) -> dict:
    """
    返回 { tw_id: anki_note } 字典
    仅包含 TW_ID 字段非空的 note
    """
    col = mw.col
    anki_index = {}

    # 遍历所有 note，筛选含有 TW_ID 字段且非空的
    note_ids = col.find_notes("")
    for nid in note_ids:
        note = col.get_note(nid)
        if TW_ID_FIELD in note and note[TW_ID_FIELD].strip():
            tw_id = note[TW_ID_FIELD].strip()
            anki_index[tw_id] = note

    return anki_index


# ============================================================================
# Step 4：同步算法
# ============================================================================

def _do_sync(mw, json_index: dict, anki_index: dict) -> dict | None:
    """
    执行同步，返回摘要字典，用户取消时返回 None
    """
    col = mw.col
    result = {
        "updated": 0,
        "updated_deck": 0,   # 其中：移动了牌组的
        "created": 0,
        "deleted": 0,
        "skipped": 0,
        "model_error": [],   # modelName 变更，需要手动处理
        "errors": [],
    }

    # ── 4.1 更新 ─────────────────────────────────────────────────────────────
    for tw_id, json_note in json_index.items():
        if tw_id not in anki_index:
            continue  # 新建在 4.2 处理

        anki_note = anki_index[tw_id]
        changed = False

        # ① 检查 modelName 变更 → 报错，记录，跳过
        anki_model_name = col.models.get(anki_note.mid)["name"]
        json_model_name = json_note.get("modelName", "")
        if anki_model_name != json_model_name:
            result["model_error"].append(tw_id)
            continue

        # ② 检查 deckName 变更 → 自动 changeDeck
        json_deck_name = json_note.get("deckName", "")
        current_deck_id = col.decks.get_current_deck().id

        # 获取该 note 当前所在 deck（取第一张卡片的 deck）
        cards = anki_note.cards()
        if cards:
            current_deck_id = cards[0].did
        current_deck_name = col.decks.name(current_deck_id)

        if current_deck_name != json_deck_name:
            target_deck_id = _get_or_create_deck(col, json_deck_name)
            if target_deck_id is None:
                result["errors"].append(f"创建 deck 失败：{json_deck_name}（TW_ID={tw_id}）")
                continue
            card_ids = [c.id for c in cards]
            col.set_deck(card_ids, target_deck_id)
            changed = True
            result["updated_deck"] += 1

        # ③ 检查 fields 变更（忽略 TW_ID 字段）
        json_fields = json_note.get("fields", {})
        for field_name, json_value in json_fields.items():
            if field_name == TW_ID_FIELD:
                continue
            if field_name not in anki_note:
                result["errors"].append(
                    f"字段不存在：{field_name}（TW_ID={tw_id}，model={anki_model_name}）"
                )
                changed = False  # 字段缺失，跳过本 note
                break
            if anki_note[field_name] != json_value:
                anki_note[field_name] = json_value
                changed = True
        else:
            # ④ 检查 tags 变更（完全覆盖）
            json_tags = json_note.get("tags", [])
            if set(anki_note.tags) != set(json_tags):
                anki_note.tags = json_tags
                changed = True

            if changed:
                col.update_note(anki_note)
                result["updated"] += 1
            else:
                result["skipped"] += 1

    # ── 4.2 新建 ─────────────────────────────────────────────────────────────
    for tw_id, json_note in json_index.items():
        if tw_id in anki_index:
            continue  # 已在 4.1 处理

        model_name = json_note.get("modelName", "")
        deck_name = json_note.get("deckName", "")
        fields = json_note.get("fields", {})
        tags = json_note.get("tags", [])

        # 检查 model 是否存在
        model = col.models.by_name(model_name)
        if model is None:
            result["errors"].append(f"model 不存在：{model_name}（TW_ID={tw_id}）")
            continue

        # 检查 model 是否含有 TW_ID 字段
        field_names = [f["name"] for f in model["flds"]]
        if TW_ID_FIELD not in field_names:
            result["errors"].append(
                f"model '{model_name}' 缺少 {TW_ID_FIELD} 字段（TW_ID={tw_id}）"
            )
            continue

        # 获取或创建 deck
        deck_id = _get_or_create_deck(col, deck_name)
        if deck_id is None:
            result["errors"].append(f"创建 deck 失败：{deck_name}（TW_ID={tw_id}）")
            continue

        # 创建 note
        note = col.new_note(model)
        note.note_type()  # 确保结构正确

        # 填充 fields（跳过 TW_ID，稍后单独写入）
        for field_name, value in fields.items():
            if field_name == TW_ID_FIELD:
                continue
            if field_name in note:
                note[field_name] = value
            else:
                result["errors"].append(
                    f"字段不存在：{field_name}（TW_ID={tw_id}，model={model_name}）"
                )
                note = None
                break

        if note is None:
            continue

        # 写入 TW_ID（仅新建时写入，后续不再修改）
        note[TW_ID_FIELD] = tw_id

        # 设置 tags
        note.tags = tags

        # 添加到 deck
        col.add_note(note, deck_id)
        result["created"] += 1

    # ── 4.3 删除 ─────────────────────────────────────────────────────────────
    to_delete = [
        tw_id for tw_id in anki_index
        if tw_id not in json_index
    ]

    # 安全保护 1：JSON 为空时禁止删除
    if len(json_index) == 0 and to_delete:
        showWarning(
            "⚠️ cards.json 中没有任何 note，为防止误删，已跳过删除操作。\n\n"
            "如需清空所有受控卡片，请手动操作。"
        )
        return result

    # 安全保护 2：大规模删除警告（绝对数量 + 相对比例双条件）
    if len(anki_index) > 0:
        ratio = len(to_delete) / len(anki_index)
        if len(to_delete) > DELETE_WARN_ABSOLUTE and ratio > DELETE_WARN_RATIO:
            confirmed = askUser(
                f"⚠️ 即将删除 {len(to_delete)} 张受控卡片\n"
                f"（占受控卡片总数的 {ratio:.0%}），是否继续？"
            )
            if not confirmed:
                return None

    for tw_id in to_delete:
        note = anki_index[tw_id]
        col.remove_notes([note.id])
        result["deleted"] += 1

    return result


# ============================================================================
# Step 5：输出摘要
# ============================================================================

def _show_summary(result: dict):
    lines = ["✅ 同步完成\n"]
    lines.append(f"  新建：{result['created']} 张")
    lines.append(f"  更新：{result['updated']} 张（其中移动牌组：{result['updated_deck']} 张）")
    lines.append(f"  删除：{result['deleted']} 张")
    lines.append(f"  跳过（无变更）：{result['skipped']} 张")

    if result["model_error"]:
        lines.append(f"\n⚠️ 需手动处理（modelName 变更）：{len(result['model_error'])} 张")
        for tw_id in result["model_error"]:
            lines.append(f"    · {tw_id}")

    if result["errors"]:
        lines.append(f"\n❌ 错误（已跳过）：{len(result['errors'])} 项")
        for err in result["errors"]:
            lines.append(f"    · {err}")

    showInfo("\n".join(lines))


# ============================================================================
# 工具函数
# ============================================================================

def _get_or_create_deck(col, deck_name: str) -> int | None:
    """获取 deck ID，不存在则自动创建，失败返回 None"""
    try:
        deck_id = col.decks.id(deck_name, create=True)
        return deck_id
    except Exception:
        return None
