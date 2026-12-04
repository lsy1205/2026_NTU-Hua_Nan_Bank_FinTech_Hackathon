# 共用測試與驗收計畫

這是未來實作的測試規格，不是測試已通過的聲明。本階段只驗證文件、schema與fixtures一致性。依賴AWS的測試列手動gate，不自動操作雲端。需求ID以MASTER為準。

## 執行層級

B：stdlibunittestpurefinancial；C：schema/API/repository/Agentfakes；A1/A2：fixtures/component/manualflow；C統整E2E。離線預期不讀credentials、不發網路。未來建議命令為 `python -m unittest discover -s backend/tests -v`；frontendtest/build命令由A1初始化後記錄，現在未存在，不能聲稱可執行。

## 精確案例（wire金額皆為minor，括號NT$）

| Test ID / P | 需求 | 輸入與操作 | 精確expected | Owner |
|---|---|---|---|---|
| T-01 P0 | FR-OF-001 | load三行seed | 3accounts、2cards、cash15,000,000 | B |
| T-02 P0 | FR-VA-001 | 初始allocation | virtuala3,000,000/b10,000,000/c2,000,000；各bankcolumn等balance | B |
| T-03 P0 | NFR-DATA-001 | allocation任一多1minor | reject ALLOCATION_MISMATCH；原state不變 | B |
| T-04 P0 | FR-OPT-001 | seed365days、livingmin2,000,000 | A→C3,000,000、before270,000、after330,000、fee0、net60,000 | B |
| T-05 P0 | FR-OPT-001 | 同seed horizon30days | before22,192、after27,123、net4,931；各估計先round再相減 | B |
| T-06 P0 | FR-OPT-003 | 初始Afreequota改0，其他同 | 允許maxfee1,500且指定生活fee後，改轉2,998,500；before270,000/after329,955/fee1,500/net58,455（見補充） | B |
| T-07 P0 | FR-OPT-003 | 單transfer A→C100,000，quota0，fee從virtual-a扣1,500 | A4,898,500/C2,100,000；cash14,998,500；living2,998,500（purpose轉100k不改用途、fee減1.5k）；expense1,500 | B |
| T-08 P0 | FR-OPT-003 | A僅5,000,000要求轉5,000,001或未知destination | rejectINSUFFICIENT_FUNDS/INVALID_ARGUMENT；state不變 | B |
| T-09 P0 | FR-OPT-002 | buy300,000electronics/online | carda6,000；cardb1,000；推薦a，不以5%名目排序 | B |
| T-10 P0 | FR-BEN-001 | cardaexpired、cardbcapused滿 | a不適用、b0；可選b但解釋0，無eligiblecard則無方案 | B |
| T-11 P0 | FR-ACC-001 | deposit後buy300,000carda/freepurpose | cash15M、reserve300k、liability300k、net14.7M、spendable14.7M、virtualcspent300k、budgetremain1.7M | B |
| T-12 P0 | FR-ACC-001 | 接T11 fullcardpayment300k | cash14.7M、reserve0/liability0、net14.7M、spent仍300k、paymentexpense0 | B |
| T-13 P0 | FR-OPT-002 | buy2,000,001而自由budget2M | BUDGET_EXCEEDED、不建plan；cardlimit再大也不放行 | B |
| T-14 P0 | FR-ACC-001 | twoactions第一筆可行第二筆超額 | 全部拒絕、inputdeep-equal原seed、0新增transactions | B |
| T-15 P0 | FR-AGENT-001 | toolamount=-1/未知tool/extrauser_id | INVALID_TOOL_ARGUMENTS/TOOL_NOT_ALLOWED；無mutation/無外部任意呼叫 | C |
| T-16 P0 | FR-PLAN-001 | chat建立depositplan | schema-validpending；cash/quota/liability/version仍初始；expiry=created+600s | C |
| T-17 P0 | FR-EXEC-001 | confirm缺approved/approved="true"/缺key | 400；不執行 | C |
| T-18 P0 | FR-EXEC-001 | sameplan/samekey兩次或並行 | 一次version0→1，一筆transfer，quota1→0；receipt相同 | C |
| T-19 P0 | FR-EXEC-001 | sameplan不同key再confirm | 409PLAN_ALREADY_EXECUTED；不改state | C |
| T-20 P0 | FR-EXEC-001 | version已1但planbase0/epoch變/expiry到 | 409STALE_STATE/DEMO_RESET或410PLAN_EXPIRED；無財務寫入 | C |
| T-21 P0 | FR-EXEC-001 | atomiccommit中途SDK失敗/回覆timeout | transaction全有或全無；unknown先讀receipt；回503時UI保留同key | C |
| T-22 P0 | FR-PLAN-001 | confirm/cancel競態 | 恰一方成功；不會cancelled又扣款 | C |
| T-23 P0 | FR-API-001 | 全fixtures/extra field/floatingmoney | schema-validfixtures；extra拒絕；*_minor非整數拒絕 | C+A1 |
| T-24 P0 | FR-UI-001 | fixture→confirm→refresh | 兩視角同epoch/version1；不使用optimistic扣款 | A1+A2 |
| T-25 P0 | NFR-SEC-001 | noJWT/wrongowner cloudrequest | 401/403；不先呼叫Bedrock/讀別人state | C |
| T-26 P0 | NFR-PERF-001 | 並行chat/SDKretry/其他Lab呼叫 | teamstart間隔>=1.1s；未拿slot不發request；<=2calls/chat | C |
| T-27 P0 | NFR-DEMO-001 | 模型不可用與networkdown | 明示fallback或503；localmemory兩條flow仍可展示；無假推論 | 全員 |
| T-28 P1 | FR-SAFE-001 | HR110/baseline70/exercise=true | 不把心率當詐騙證據，probabilitynull | B+A2 |
| T-29 P1 | FR-SAFE-001 | HRnormal但pressure/newrecipient | additional_questions，不自動證明安全；安全off仍可P0 | B+A2 |

### T-06 精確補充

fee從A/生活扣1,500minor，A after=1,998,500不符合account-a最低2,000,000，因此原3,000,000transfer不可行。規則要求保留fee空間，改轉2,998,500（NT$29,985）：A2,000,000，C4,998,500，B8,000,000。afterinterest=329,955，before270,000，fee1,500，net58,455。purpose_moves：儲蓄2,000,000、生活998,500；生活總額因fee減1,500。若使用者要求保護生活總額不得減少，fee改由允許的自由用途來源或回無方案；本測試明確允許生活費用支出1,500，constraints.max_transfer_cost_minor=1,500，不能使用seed的maxfee0。

### 會計測試補充

protected用途的「保護」預設不得降低，只有明示fee來源與maxfee授權可付費；seed免費情境無此例外。T07亦明示允許生活fee。純函式transfer驗證與depositoptimizer要用同一minima/fee規則。

## AWS connectivity（待授權手動，非已完成）

C依AWS_SETUP先確認identity/region/resource status與現有permissions；CloudWatch可見、DynamoDB只讀Mockkeys、Bedrock一次短prompt。任何seed寫入、confirm模擬DB變更、部署或IAM調整，都要在正式開發階段另獲授權並由人操作；本規劃不做。記錄時間、region、成功/錯誤code，不貼credentials。

## E2E release gate

先deposit，再payment，最後重新問一次規劃並證明讀到version2與reserve限制；重置後重新跑完全相同數字。確認cancel/expired/stale/duplicate至少各一例。影片只包含實際跑通的flow；測試報告列environment/command/結果/限制，不只寫「看起來正常」。
