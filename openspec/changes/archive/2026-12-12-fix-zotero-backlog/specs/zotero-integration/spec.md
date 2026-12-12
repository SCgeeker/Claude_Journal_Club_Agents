# zotero-integration Spec Delta

## MODIFIED Requirements

### Requirement: 依頁面版面決定閱讀順序
抽取 PDF 文字時，系統 MUST 依每頁文字的幾何位置判定版面，MUST NOT 要求提供期刊名稱或文章類型。橫跨全頁的區塊（標題、摘要、全寬圖表與圖說）MUST 與分欄區域分開抽取，不得被欄間切斷。分欄區域 MUST 支援單欄、雙欄與三欄，並依由左至右、欄內由上至下的順序輸出。左右欄基線未對齊 MUST NOT 使雙欄頁被判為單欄。

#### Scenario: 左右欄基線不對齊
- **WHEN** 雙欄頁的左右欄各行高度互相錯開
- **THEN** 先輸出完整左欄再輸出右欄，兩欄文字不逐行交錯

#### Scenario: 全寬摘要在雙欄正文之上
- **WHEN** 頁面上半為橫跨全頁的摘要，下半為雙欄正文
- **THEN** 摘要的句子保持連續，之後依序為左欄與右欄

#### Scenario: 三欄頁面
- **WHEN** 頁面正文排成三欄
- **THEN** 依左、中、右的順序輸出，各欄句子保持連續

#### Scenario: 單欄頁面
- **WHEN** 頁面為單欄，且含縮排清單或並排圖
- **THEN** 正文不被當成多欄切開

#### Scenario: 單欄頁上的圖內小字
- **WHEN** 單欄頁的圖內小字（座標軸刻度、圖例）排成並排的直行
- **THEN** 該頁仍判為單欄；欄數依正文字級的文字判定

#### Scenario: 右欄全為小字參考文獻
- **WHEN** 雙欄頁的正文字級文字都在左欄，右欄幾乎全是字級較小的參考文獻
- **THEN** 納入小字再判一次，該頁判為雙欄，左右欄不逐行交錯；只有正文字級的文字幾乎都不跨過欄間時才採用此判定

### Requirement: 未定稿警告
PDF 帶有未定稿標示（Accepted Article、Article in Press／校樣、bioRxiv／medRxiv preprint、Author Manuscript、arXiv 側邊章（含 2007 年以前的編號）、Accepted Manuscript、未經同儕審查的 preprint）時，系統 MUST 在 `warnings` 說明種類，並建議改用正式出版的 PDF。系統 MUST NOT 因此停止處理，因為有些 preprint 沒有正式版。比對時 MUST 容許旋轉文字逐字反序，且 MUST NOT 把授權聲明中的「Author Accepted Manuscript (AAM)」當成稿件標示，也 MUST NOT 因參考文獻引用 preprint 或內文討論 preprint 而發警告。

#### Scenario: Accepted Article 稿件
- **WHEN** 兩頁以上帶有旋轉的「Accepted Article」浮水印
- **THEN** 照常輸出正文，`warnings` 建議改用正式出版的 PDF

#### Scenario: 授權聲明提到 AAM
- **WHEN** 首頁只在授權聲明中提到「any Author Accepted Manuscript (AAM) version」
- **THEN** 不發未定稿警告

#### Scenario: 標示未經同儕審查
- **WHEN** 首頁標示 `This paper has not been peer reviewed`，或帶有 PeerJ Preprints、Preprints.org 的頁尾
- **THEN** `warnings` 說明這是未經同儕審查的 preprint，並建議若已正式出版請改用正式版

#### Scenario: 參考文獻引用 preprint
- **WHEN** 正式出版的論文在多頁參考文獻中出現「bioRxiv preprint」「PeerJ Preprints」
- **THEN** 不發未定稿警告
