# TRANSACTION_SAFETY 模組規格

## 1. 模組概述

以交易與使用者意圖為主、合成生理訊號為輔，展示額外查證流程；不影響P0。

## 2. 目的

以交易與使用者意圖為主、合成生理訊號為輔，展示額外查證流程；不影響P0。 對外故事見 [PRODUCT_VISION](../PRODUCT_VISION.md)。

## 3. 主需求 IDs

FR-SAFE-001、NFR-SEC-001；優先級以 [MASTER_REQUIREMENTS](../MASTER_REQUIREMENTS.md) 為準。

## 4. Owner

B（合成規則）+ A2（UI），Creview

## 5. 職責

獨立optional assess函式、合成輸入、可解釋提示與科學限制；不量測真生理資訊。

## 6. 輸入

P1 syntheticcontext：amount_minor,new_recipient,protected_funds,pressure,baseline_bpm,current_bpm,signal_quality,recent_exercise。均非真人資料。

## 7. 輸出

RiskAssessment；recommendation與signals/limitations；fraud_probability永遠null。

## 8. 資料模型

RiskAssessment；P1輸入schema須先經C契約變更，不提前實作未定endpoint。；欄位見 [DATA_SCHEMA](../contracts/DATA_SCHEMA.md)，不可另定。

## 9. API／函式介面

擬議 assess_context(context:dict)->RiskAssessment，P1 API需另定；不新增execute權限。

[API contract](../contracts/API_CONTRACT.md)；[tool contract](../contracts/AGENT_TOOL_CONTRACT.md)。

## 10. 依賴

先通完整P0；feature flag預設off；無裝置/Bedrock依賴。

## 11. 功能需求

P1壓力/新收款/保護儲蓄可建議additionalquestions；recentexercise或差訊號使心率證據不採用；postpone不可自動變成execute。

## 12. 非功能需求

NFR-DATA-001/NFR-SEC-001：相同輸入/時鐘結果可重現、無secret、無真實資料。純函式 <200ms 為測試目標；UI/API需可顯示忙碌與失敗，不無限等待。

## 13. P0／P1／P2

需求ID所列P0先完成；本模組其他等級：P2rPPG/PPG/wearable/voicebiometrics/醫療壓力偵測；不做準確率宣稱。 若optional未做，不能阻擋主要閉環。

## 14. 實作方式

不輸出分數或機率；若要heuristic分數需另定契約、明示未驗證；只有使用者被告知的synthetic情境；normalconfirmation不是安全保證。

## 15. 邊界情況

心率正常但壓力話術、運動後高心率、差訊號、缺baseline；不得把正常心率視為放行依據。

## 16. 錯誤處理

INVALID_SYNTHETIC_CONTEXT；module disabled時主流程照常，只顯示未啟用，不假裝已評估。

## 17. 安全考量

禁止上傳真biometric/health；未驗證詐騙偵測/醫療效能，不宣稱首創；若未來真感測先做本地、自願、隱私規劃，不在本次AWS。

## 18. 驗收條件

高心率+運動不輸出詐騙結論；正常心率+受催促仍追問；risk off不影響兩個P0flow。

## 19. 單元測試例

baseline70/current110/recentexercise=true→忽略heart-rate證據；pressure=true/newrecipient=true→additionalquestions；任何情境fraud_probability=null。

## 20. 整合測試例

如啟用，plan riskassessment可呈現但不能由A2跳過confirm；postpone顯示獨立阻擋狀態，必須重新規劃才解除。 參考 [TEST_PLAN](../TEST_PLAN.md)。

## 21. 明確不做

P2rPPG/PPG/wearable/voicebiometrics/醫療壓力偵測；不做準確率宣稱。

## 22. 建議實作檔案

backend/safety/（P1）；frontend/src/components/safety/（P1）；backend/tests/safety/（P1）

以上皆為未來路徑；本規劃階段不建立產品程式。請依 [TEAM_ASSIGNMENTS](../TEAM_ASSIGNMENTS.md) ownership 開工。
