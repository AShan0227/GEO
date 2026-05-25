# Account Safety Boundaries

刺猬真实入口采样默认进入保护模式，目标是先保护账号，再追求吞吐。

## Sampling Stages

- `needs_login`: 只允许登录准备，不参与采样。
- `canary`: 新号默认阶段，单轮最多 3 条，用于健康检查和小批量验收。
- `warming`: 小批量通过后进入，单轮最多 20 条。
- `active`: 稳定后进入，单轮最多 80 条。
- `trusted`: 长期稳定账号，单轮最多 120 条。
- `verification_hold`: 登录、短信、扫码、滑块或图片验证码等待人工处理，不参与采样。
- `quarantined` / `suspended` / `blocked`: 不参与采样。

## Platform Worker Caps

- 豆包：最多 3 个账号并发。
- 元宝：最多 2 个账号并发。
- DeepSeek：最多 2 个账号并发。
- Kimi：最多 6 个账号并发。
- ChatGPT / Perplexity / Gemini：最多 2 个账号并发。

## Hard Stop Events

账号出现以下状态后，当前账号队列立即停止，不继续分配后续任务：

- 登录失效或需要重新登录。
- 短信、扫码、滑块、图片验证码。
- 账号禁言、受限、封禁。
- 平台频控、访问过快、稍后再试。
- 浏览器或页面连续异常。
- 提交后没有有效回答。

触发 hard stop 后，该账号当前队列立即停止。普通无答案、浏览器错误和频控进入冷却；登录失效、短信、扫码、滑块和图片验证码进入 `human-verification-worklist`，状态改为 `needs_verification / verification_hold`。

## Promotion Rule

新账号上线顺序：

1. 登录完成后保持 `canary`。
2. 先跑 3 条健康样本。
3. 没有验证码、频控、禁言、无答案、浏览器错误，再升到 `warming`。
4. `warming` 连续小批稳定后，再升到 `active`。
5. 任何异常都先降级或隔离，不补跑、不硬冲。

## Verification Recovery

验证码和登录恢复只允许 Human-in-the-loop：

1. 正式采样中一旦触发图片验证码或登录验证，采样器必须停留在当前验证页面，默认等待 10 分钟，不继续给同一账号打开新窗口。
2. 系统立即保存截图、HTML 快照、network log、profile 路径和 `*.manual_intervention.json` 标记。
3. 批次结束后自动生成 `human-verification-worklist`，并把账号池状态改为 `needs_verification / verification_hold`。
4. 操作员在保留的 browser profile 中完成验证。
5. 验证后只跑 1-3 条 canary。
6. canary 有真实回答和证据文件，账号才回到 `warming`。
7. 不能自动破解图片验证码，不能用无关问题伪装真人，不能为了吞吐绕过平台保护。

## Secret Boundary

账号池文件只允许保存 alias、平台、profile 路径、状态、限额和备注。

手机号、邮箱、密码、验证码、cookie、token、API secret 必须放在本地密钥文件或后续密钥管理里，不能进入报告、客户材料或账号池 JSON。
