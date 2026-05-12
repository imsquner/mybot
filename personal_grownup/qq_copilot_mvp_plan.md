# QQ 私聊到 Copilot 最小闭环设计（MVP）

日期：2026-04-03

## 目标

在尽量不改无关模块的前提下，实现：

1. 主路径：QQ 私聊消息进入后，优先走 VS Code 内 Copilot 自动化对话。
2. 兜底路径：Copilot 自动化失败时，自动回退到现有 mybot 模型链路，确保 QQ 一定有响应。

## 已有链路与插入点

### 现有入站链路（已存在）

- QQ SDK 入站事件：mybot/channels/qq_official.py 的 _QQOfficialBotClient.on_c2c_message_create
- 入站统一处理：mybot/channels/qq_official.py 的 QQOfficialChannel.handle_sdk_message
- 统一消息构建：mybot/channels/qq_official.py 的 QQOfficialChannel._to_unified_message
- 业务主处理：mybot/bot.py 的 BotApplication.handle_message
- 默认模型链路：mybot/bot.py 的 BotApplication._handle_model_flow

### 建议插入的桥接层（最小新增）

1. 新增文件：mybot/copilot_bridge.py
- 定义 CopilotBridgeResult（ok / fallback / reason / elapsed_ms）。
- 定义 VSCopilotBridge（只负责“请求 Copilot 自动化并等待结果”）。
- 仅返回文本，不参与路由与会话落盘。

2. 修改文件：mybot/config.py
- 在 BotConfig 增加 copilot 配置段（可选，默认关闭），建议字段：
  - enabled: bool
  - qq_c2c_only: bool
  - timeout_seconds: int
  - retry_attempts: int
  - retry_backoff_ms: int
  - automation_mode: str（command/file_polling/mock）

3. 修改文件：mybot/bot.py
- 在 BotApplication.__init__ 初始化 self.copilot_bridge（当配置开启时）。
- 在 BotApplication.handle_message 开头增加“Copilot 主路径闸门”逻辑：
  - 条件：channel=qq_official 且 metadata.source_type=c2c 且 copilot.enabled
  - 尝试：调用 self._handle_copilot_bridge(message)
  - 失败：记录审计事件后回退现有 _handle_model_flow
- 新增方法 _handle_copilot_bridge(message) -> str
  - 内部做超时、重试、回退判定
  - 成功返回 Copilot 文本
  - 失败时抛出可识别异常或返回 fallback 标记

4. 修改文件：mybot/channels/qq_official.py（可选，尽量少改）
- 现有逻辑已能回发文本，通常不需要改。
- 仅建议在 handle_sdk_message 增加一条 debug 日志，标注 source_type=c2c 与 message_id，方便追踪桥接链路。

## 主路径流程（MVP）

1. QQ 私聊触发 on_c2c_message_create
2. QQOfficialChannel.handle_sdk_message 构建 UnifiedMessage
3. BotApplication.handle_message 命中 Copilot 主路径闸门
4. 调用 VSCopilotBridge.request_reply(...)
5. 成功：返回 Copilot 文本 -> QQ reply
6. 失败：进入 fallback -> _handle_model_flow -> QQ reply

## 失败策略（超时、重试、回退）

### 超时

- 单次 Copilot 自动化超时：timeout_seconds（建议 20~30 秒）
- 超时即认为主路径失败，不继续阻塞 QQ 响应

### 重试

- retry_attempts 建议 2（总尝试 = 1 + 1）
- 仅对可重试错误重试：超时、临时 I/O、自动化进程非 0 但可恢复
- backoff: 指数退避或线性退避（建议 300ms, 700ms）

### 回退

- 任一条件触发立即回退现有模型链路：
  - 重试耗尽
  - 收到不可重试错误（配置错误、协议错误、解析错误）
  - Copilot 返回空文本
- 回退时仍保留当前会话与审计日志，保证可追踪

### 用户可见行为

- 正常不暴露内部细节，直接返回可读回复
- 若主路径失败并回退成功，可在 debug 模式附加短标记（例如“[fallback]”），默认关闭

## 可测试方案

### 单元测试（优先）

1. 新增 tests/test_copilot_bridge.py
- 成功场景：bridge 返回文本
- 超时场景：触发 TimeoutError
- 重试场景：首轮失败次轮成功
- 回退判定：bridge 失败后返回 fallback 标记

2. 扩展 tests/test_bot_search.py 或新增 tests/test_bot_copilot_bridge.py
- 用 monkeypatch 注入 FakeBridge：
  - 成功时 handle_message 返回 Copilot 文本
  - 失败时 handle_message 回落到 _handle_model_flow 输出
- 断言审计事件包含 copilot_primary_success / copilot_primary_failed / copilot_fallback_used

3. 扩展 tests/test_qq_official.py
- 保持现有 c2c 收发测试
- 新增“主路径失败仍回复”场景：handler 抛异常后仍得到回退回复（可通过 BotApplication 假对象模拟）

### 集成冒烟（本地）

1. mock 模式
- 在 config/config.json 中开启 copilot.enabled=true，automation_mode=mock
- 发送 c2c 消息，验证 reply 走主路径文本

2. 强制失败模式
- 让 bridge 固定超时，验证最终仍收到 fallback 回复
- 检查 logs/audit.log 存在失败与回退事件

3. 回归
- 群聊与频道消息不应走 Copilot 主路径（若 qq_c2c_only=true）

## 最小改造顺序（建议）

1. 先加 mybot/copilot_bridge.py 与最小 Fake 实现（不接真实自动化）
2. 再在 mybot/bot.py 接入闸门与回退
3. 补配置解析（mybot/config.py）
4. 补 3 组测试（bridge、bot、qq_official）
5. 最后再把 bridge 从 mock 切到真实 VS Code 自动化执行器

## 备注

- 真实 Copilot 自动化执行器建议做成可替换驱动：
  - Driver A: VS Code 命令驱动
  - Driver B: 文件队列轮询
  - Driver C: mock（测试用）
- 先上线“可回退”的 MVP，比一次性追求全自动稳定更重要。
