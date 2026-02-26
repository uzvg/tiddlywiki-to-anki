# TiddlyWiki → Anki 单向同步插件

## 功能概述

从 TiddlyWiki 单向同步 flashcard 到 Anki，基于声明式镜像同步：

> Anki 中存在的 TW_ID 集合 = cards.json 中的 noteId 集合

---

## 安装方法

1. 打开 Anki，进入 **工具 → 插件 → 打开插件文件夹**
2. 将整个 `tw_anki_sync` 文件夹复制到插件目录中
3. 重启 Anki

---

## 前置条件

### 1. 安装 TiddlyWiki（Node.js 版）
```bash
npm install -g tiddlywiki
```

### 2. 配置 TiddlyWiki 构建目标

在你的 wiki 的 `tiddlywiki.info` 文件中，确保 `build` 字段包含：

```json
{
  "build": {
    "flashcards-index": [
      "--output", "output",
      "--rendertiddler",
        "$:/plugins/your-plugin/flashcards-exporter",
        "cards.json",
        "text/plain"
    ]
  }
}
```

> 具体命令取决于你的导出插件实现，输出文件须为 `output/cards.json`。

### 3. Anki 模型配置

所有参与同步的 Anki note type（模型）必须包含字段：

```
TW_ID
```

要求：
- 永远存在，不参与卡片正面/背面渲染
- 不允许手动修改

---

## 使用方法

### 设置 Wiki 路径

1. 点击菜单栏 **TW Sync → 设置…**
2. 填写或选择 Wiki 目录（包含 `tiddlywiki.info` 的目录）
3. 点击「检查 tiddlywiki 命令」和「检查 Wiki 路径」验证环境
4. 点击「确定」保存

### 执行同步

- 点击菜单栏 **TW Sync → 立即同步**
- 或使用快捷键 **Ctrl+Shift+S**

---

## 同步逻辑说明

| 情况 | 行为 |
|------|------|
| TW 有，Anki 无 | 新建 |
| TW 有，Anki 有，内容不同 | 覆盖更新（fields、tags、deckName） |
| TW 有，Anki 有，内容相同 | 跳过 |
| TW 无，Anki 有 | 删除 |
| modelName 发生变更 | 报错跳过，需手动处理 |
| deckName 发生变更 | 自动移动牌组 |

## 安全保护

- **JSON 为空**：禁止执行任何删除操作
- **大规模删除**：删除数量 > 80 张 **且** 超过受控卡片总数 80% 时，弹出确认框

---

## cards.json 格式

```json
{
  "_meta": { "version": 1 },
  "notes": {
    "uuid-1": {
      "modelName": "Basic",
      "deckName": "Default",
      "fields": {
        "Front": "<p>Question?</p>",
        "Back": "<p>Answer.</p>"
      },
      "tags": ["tag1", "tag2"]
    }
  }
}
```

---

## 文件结构

```
tw_anki_sync/
├── __init__.py          # 插件入口，注册菜单和快捷键
├── sync.py              # 核心同步逻辑
├── settings_dialog.py   # 设置对话框
├── config.py            # 配置读写
├── config.json          # 默认配置
├── manifest.json        # Anki 插件元信息
└── README.md
```
