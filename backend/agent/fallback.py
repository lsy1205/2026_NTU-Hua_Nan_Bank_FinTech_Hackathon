"""Explicit deterministic demo routing, not claimed to be AI inference."""

import re


class FallbackAgent:
    mode = "fallback_demo"

    def respond(self, runtime, message):
        # Exact allowlisted templates never silently ignore extra user constraints.
        normalized = re.sub(r"[\s，,。？！?!]", "", message)
        if normalized in {"買三千元耳機應用哪張卡", "買三千元耳機", "買3000元耳機", "我想買一副三千元的耳機應該使用哪張信用卡"}:
            runtime.run("recommend_payment", {
                "amount_minor": 300000, "virtual_account_id": "virtual-c", "category": "electronics",
                "channel": "online", "merchant": "Mock Electronics",
            })
        elif normalized in {"提高利息保留兩萬元生活流動資金", "提高利息並保留兩萬元生活費", "我想把存款利息提高但必須保留兩萬元生活費"}:
            runtime.run("optimize_deposits", {"horizon_days": 365, "minimum_living_minor": 2000000})
        elif normalized in {"預算", "自由支出可用預算", "我有多少可用預算", "我還有多少可用預算"}:
            budget = runtime.run("calculate_budget", {"virtual_account_id": "virtual-c"})
            return f"展示腳本：自由支出可用 {budget['spendable_minor'] // 100:,} 元；此為工具結果，非 AI 推論。"
        else:
            return "目前為展示腳本模式，可試：提高利息並保留兩萬元生活費，或購買三千元耳機。"
        return "展示腳本已完成工具規劃；尚未執行，請檢視方案。"
