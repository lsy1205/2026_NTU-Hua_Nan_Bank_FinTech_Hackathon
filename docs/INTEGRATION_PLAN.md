# 整合計畫

## 合入順序

1. C凍結contracts1.0.0與backendmodel/errors；A1建立frontendrepo骨架/sharedtypes/client；B交seed與validator；A2先用Props+fixtures。
2. B交bank_transfer candidate/apply；C先用fallback建立pendingplan；A2confirm/cancel；A1refresh。這是第一個整合閘。
3. C替換fakeB為實際functions；驗證金額與rollback，不只schema。Bedrockadapter獨立替換fallback，responsemode真實反映。
4. B交payment/accounting，C串approveexecute，A2顯示cap比較，A1顯示reserve/liability。第二個整合閘。
5. cloud驗證/手動部署僅後續授權；auth沒好就固定local。不要把Lab函式覆寫成產品。

## 共享前端協議

A1唯一sharedtype/client/context；A2只引用。AgentPanel接dashboard與onStateChanged。confirm成功先讀回authoritative dashboard；若跨版本response較舊，不覆蓋已取得較新version。比較(epoch,version)，epoch不同必須完整resetUI，不比較數字大小。

mockclient與HTTPclient同interface；固定casesuccess/cancel/expired/stale/dependencyerror。付款比較資料若不在ChatResponse欄位，就用plan.reasoning或先提契約變更，不讓A2自行inventfield。

## Backend整合協議

B只收dict/int/now、回schema-validdict；C負責auth、clock、planID、candidate registry、commit。apply_actions不加version，Ccommit唯一+1。B不接boto3/C不重寫B計算。DomainError由C提供code/message，HTTPmapping見API契約。

memory與Dynamo同repositorytests：concurrentconfirm、cancelrace、stale、unknowncommit、samekeyreplay。只有Dynamoadapter需要AWS；其餘能offline測試。

## Gate清單

- 契約：JSON Schema valid、例子matching、APIrefs可解析、無moneyfloat。
- Verticalslice：version0→1，A50k→20k、C20k→50k、ABC不變、quota1→0。
- Payment：version1→2、cardAoutstanding3k、Creserve3k、cash150k、net147k。
- Safety：未啟用不阻斷P0；啟用不得用心率自動認定詐騙。
- Submission：truthfulmode、影片/PDF/Repo可開啟，必要檔案本地備份。

C維護integrationissue表：ID、需求、owner、reproduce、expected/actual、decision、ETA；每個gate只同步新的blocker，不各自修改contract繞過問題。
