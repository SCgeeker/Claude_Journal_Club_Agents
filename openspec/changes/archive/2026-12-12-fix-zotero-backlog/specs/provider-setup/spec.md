# provider-setup Spec Delta

## ADDED Requirements

### Requirement: 備援失敗時列出各供應商錯誤
依序嘗試多個供應商而全部失敗時，錯誤訊息 MUST 依嘗試順序列出每個供應商的名稱與各自的錯誤，MUST NOT 只顯示最後一個。單一供應商的錯誤過長時 MUST 截短，以免淹沒其他供應商的訊息。

#### Scenario: 主要供應商額度用盡、備援模型停用
- **WHEN** 第一個供應商回報額度用盡，備援供應商回報模型已停用
- **THEN** 錯誤訊息同時包含兩者，且額度用盡列在前面

## MODIFIED Requirements

### Requirement: NVIDIA 任務分流預設模型
當使用者選擇 nvidia 供應商但未指定模型時，系統 SHALL 使用集中定義的單一預設模型（目前為 `nvidia/nemotron-3-ultra-550b-a55b`），投影片、卡片、使用嚮導與設定檢查共用。環境變數 `NVIDIA_SLIDES_MODEL`、`NVIDIA_ZETTEL_MODEL` MUST 可分別覆寫投影片與卡片的預設；使用者明確指定的 `--model` MUST 優先於兩者。模型回應 404 或 410 時，錯誤訊息 MUST 指出模型名稱與改用其他模型的方式。

#### Scenario: 未指定模型
- **WHEN** 以 `provider="nvidia"` 生成投影片或 Zettel 卡片，未指定 model 也未設環境變數
- **THEN** 實際使用的模型為 `nvidia/nemotron-3-ultra-550b-a55b`

#### Scenario: 環境變數覆寫
- **WHEN** 設定 `NVIDIA_ZETTEL_MODEL` 後生成卡片且未指定 model
- **THEN** 使用該環境變數指定的模型

#### Scenario: 明確 model 覆寫分流
- **WHEN** 以 `provider="nvidia"` 並明確指定 model 生成
- **THEN** 使用指定的模型，不套用預設

#### Scenario: 模型已停用
- **WHEN** NVIDIA 回應 410
- **THEN** 錯誤訊息包含模型名稱，並說明可用 `--model` 或環境變數改用其他模型
