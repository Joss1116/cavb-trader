"""Reemplazo de Logger.mqh: en vez de CSV en MQL5/Files, envia todo al "sink" (Postgres + consola)."""
import logging

from .types import SIGNAL_LONG, SIGNAL_SHORT
from .utils import CAVB_BlockReasonToString, CAVB_DirectionToString

log = logging.getLogger("cavb")

PAPER_FIELDS = ["signal_id", "context_profile", "symbol", "direction", "entry_time", "exit_time", "entry_price",
                "exit_price", "sl", "tp", "volume", "risk_money", "risk_reward_ratio", "sl_buffer_atr",
                "trade_management_mode", "entry_model", "trigger_hour", "trigger_minute", "risk_multiplier",
                "learned_strength_score", "learned_strength_tier", "learned_context_score", "learned_context_tier",
                "learned_hostility_score", "learned_hostility_tier", "learned_conviction_score",
                "learned_conviction_tier", "learned_payoff_score", "learned_quality_grade", "learned_exit_profile",
                "robust_quality_score", "robust_quality_tier", "setup_quality_score", "scalping_opportunity_score",
                "directional_di_separation", "directional_rsi_bias", "flow_context_score",
                "trade_directional_momentum_atr", "result_r", "exit_reason", "bars_held", "mfe_r", "mae_r"]


class NullSink:
    def event(self, level, name, detail):
        pass

    def signal(self, row):
        pass

    def paper_trade(self, row):
        pass

    def regime(self, row):
        pass


_sink = NullSink()


def set_sink(sink):
    global _sink
    _sink = sink


class CAVBLogger:
    def __init__(self):
        self.comment = ""
        self.last_regime = ""

    def Init(self, comment, *flags):
        self.comment = comment
        return True

    def Close(self):
        pass

    def Event(self, level, name, detail):
        if name in ("TICK_SEEN",):
            return
        getattr(log, {"ERROR": "error", "WARN": "warning"}.get(level, "info"))("%s %s", name, detail)
        _sink.event(level, name, detail)

    def Snapshot(self, snapshot):
        pass

    def Regime(self, snapshot, state):
        self.last_regime = state.label
        _sink.regime({"time": snapshot.time, "label": state.label, "confidence": state.confidence,
                      "trend_score": state.trend_score, "volatility_score": state.volatility_score})

    def Signal(self, snapshot, signal):
        if signal.direction not in (SIGNAL_LONG, SIGNAL_SHORT) and not signal.valid:
            return
        _sink.signal({
            "bar_time": snapshot.time, "signal_id": signal.signal_id, "valid": bool(signal.valid),
            "direction": CAVB_DirectionToString(signal.direction), "entry_model": signal.entry_model,
            "block_reason": CAVB_BlockReasonToString(signal.block_reason), "hour": snapshot.trigger_hour,
            "risk_multiplier": signal.risk_multiplier, "rr": signal.risk_reward_ratio,
            "quality_grade": signal.learned_quality_grade, "strength_tier": signal.learned_strength_tier,
            "context_profile": signal.context_profile, "management_mode": signal.trade_management_mode,
            "setup_quality": signal.setup_quality_score, "regime": self.last_regime,
            "spread": snapshot.spread, "atr": snapshot.atr_trigger,
        })

    def PaperTrade(self, *args):
        row = dict(zip(PAPER_FIELDS, args))
        row["direction"] = CAVB_DirectionToString(row.get("direction", 0))
        _sink.paper_trade(row)

    def ShadowOpportunity(self, *args):
        pass

    def TradeLifecycle(self, *args):
        pass

    def ThesisDecision(self, *args):
        pass

    def TargetContinuation(self, *args):
        pass
