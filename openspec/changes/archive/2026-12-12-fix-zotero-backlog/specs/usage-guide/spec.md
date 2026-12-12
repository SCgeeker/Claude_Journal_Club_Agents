# usage-guide Spec Delta

## MODIFIED Requirements

### Requirement: 指定 LLM 建議指令
系統 SHALL 提供 `suggest_command(request_text, *, provider="auto", model=None) -> GuideResult`，將使用說明與使用者需求送給指定供應商的 LLM（重用既有多供應商呼叫），回傳建議的 CLI 指令文字與所用供應商。此為單次問答，MUST NOT 自動執行任何生成工具。

#### Scenario: 指定供應商回覆建議
- **WHEN** 以 `provider="anthropic"` 呼叫 `suggest_command("把 paper.pdf 做成教學風格投影片")`（LLM 呼叫被 mock）
- **THEN** 送給 LLM 的提示同時包含使用說明與該需求；回傳 `GuideResult`，其 `suggestion` 為 LLM 回覆、`provider_used == "anthropic"`

#### Scenario: 供應商不可用時報錯
- **WHEN** 指定的供應商無法呼叫（金鑰未設定或連線失敗）
- **THEN** 拋出 `ProviderUnavailableError`，`hint` 提示執行 `uv run setup`

#### Scenario: NVIDIA 問答用預設模型
- **WHEN** 以 `provider="nvidia"` 且未指定 model 呼叫 `suggest_command`
- **THEN** 實際使用的模型為 provider-setup 定義的 NVIDIA 預設模型
