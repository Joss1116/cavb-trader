"""Traducido automaticamente desde PositionManager.mqh (CAVB v3). No editar a mano."""
import copy  # noqa: F401

from ..mql import *  # noqa: F401,F403
from ..types import *  # noqa: F401,F403
from ..config import C  # noqa: F401


class CAVBPositionManager:
    def __init__(self):
        self.m_trade = CTrade()
        self.m_tracked_tickets = []
        self.m_initial_risks = []

    def IsPartialRunner(self, comment):
        return StringFind(comment, "PR") == 0

    def PartialRunnerBaseRR(self, comment):
        if not self.IsPartialRunner(comment):
            return 0.0
        separator = StringFind(comment, "|")
        if separator <= 2:
            return 0.0
        return float(StringToInteger(StringSubstr(comment, 2, separator - 2))) / 100.0

    def PositionMetadata(self, comment):
        start = 0
        if self.IsPartialRunner(comment):
            runner_separator = StringFind(comment, "|")
            if runner_separator < 0:
                return ""
            start = runner_separator + 1
        end = StringFind(comment, "|", start)
        if end < 0:
            end = StringLen(comment)
        return StringSubstr(comment, start, end - start)

    def PartialRunnerStateKey(self, ticket, open_time_msc):
        return "CAVB.PR." + str(AccountInfoInteger(ACCOUNT_LOGIN)) + "." + str(ticket) + "." + str(open_time_msc)

    def NormalizePartialVolume(self, requested, total):
        min_volume = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN)
        step = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP)
        if min_volume <= 0.0 or step <= 0.0:
            return 0.0
        value = MathFloor(requested / step + 1e-8) * step
        value = NormalizeDouble(value, 8)
        if value < min_volume or total - value < min_volume - 1e-8:
            return 0.0
        return value

    def ResolveInitialRisk(self, ticket, entry, sl):
        for i in range(0, ArraySize(self.m_tracked_tickets)):
            if self.m_tracked_tickets[i] == ticket:
                return self.m_initial_risks[i]
        initial_risk = MathAbs(entry - sl)
        if initial_risk <= 0.0:
            return 0.0
        index = ArraySize(self.m_tracked_tickets)
        ArrayResize(self.m_tracked_tickets, index + 1)
        ArrayResize(self.m_initial_risks, index + 1)
        self.m_tracked_tickets[index] = ticket
        self.m_initial_risks[index] = initial_risk
        return initial_risk

    def IsStrongRunner(self, comment):
        metadata = self.PositionMetadata(comment)
        return StringFind(metadata, "QAP") >= 0 or StringFind(metadata, "SP") >= 0 or StringFind(metadata, "CR") >= 0

    def ResolveLearnedProtection(self, comment, trigger_r, lock_r):
        trigger_r.v = C.Learned_Protect_Base_Trigger_R
        lock_r.v = C.Learned_Protect_Base_Lock_R
        metadata = self.PositionMetadata(comment)
        continuation = StringFind(metadata, "CR") >= 0 or StringFind(metadata, "CC") >= 0
        strong = StringFind(metadata, "QAP") >= 0 or StringFind(metadata, "SP") >= 0 or StringFind(metadata, "CR") >= 0
        if continuation:
            trigger_r.v = C.Learned_Protect_Continuation_Trigger_R
            lock_r.v = C.Learned_Protect_Continuation_Lock_R
        if strong:
            trigger_r.v = MathMax(trigger_r.v, C.Learned_Protect_Strong_Trigger_R)
            lock_r.v = MathMax(lock_r.v, C.Learned_Protect_Strong_Lock_R)
        if trigger_r.v <= 0.0 or lock_r.v < 0.0 or lock_r.v >= trigger_r.v:
            return False
        return True

    def ReevaluateThesis(self, snapshot):
        if not C.Use_Dynamic_Trade_Thesis or not snapshot.valid:
            return
        total_positions = PositionsTotal()
        for i in range(0, total_positions):
            ticket = PositionGetTicket(i)
            if ticket == 0 or not PositionSelectByTicket(ticket):
                continue
            if PositionGetString(POSITION_SYMBOL) != _Symbol or int(PositionGetInteger(POSITION_MAGIC)) != C.MagicNumber:
                continue
            type_ = int(PositionGetInteger(POSITION_TYPE))
            direction = (SIGNAL_LONG if type_ == POSITION_TYPE_BUY else SIGNAL_SHORT)
            open_time = int(PositionGetInteger(POSITION_TIME))
            bars_held = iBarShift(_Symbol, C.Trigger_Timeframe, open_time, False)
            if bars_held < C.Dynamic_Thesis_Min_Bars:
                continue
            entry = PositionGetDouble(POSITION_PRICE_OPEN)
            sl = PositionGetDouble(POSITION_SL)
            tp = PositionGetDouble(POSITION_TP)
            initial_risk = self.ResolveInitialRisk(ticket, entry, sl)
            if initial_risk <= 0.0:
                continue
            current_price = (snapshot.bid if type_ == POSITION_TYPE_BUY else snapshot.ask)
            floating_r = ((current_price - entry) / initial_risk if type_ == POSITION_TYPE_BUY else (entry - current_price) / initial_risk)
            thesis_score = CAVB_DynamicThesisScore(snapshot, direction)
            self.m_trade.SetExpertMagicNumber(int(C.MagicNumber))
            self.m_trade.SetDeviationInPoints(C.Max_Deviation_Points)
            if C.Dynamic_Thesis_Allow_Close and thesis_score <= C.Dynamic_Thesis_Invalidate_Score and floating_r <= C.Dynamic_Thesis_Close_Max_R:
                self.m_trade.PositionClose(ticket)
            elif thesis_score <= C.Dynamic_Thesis_Protect_Score and floating_r >= C.Dynamic_Thesis_Protect_Min_R:
                protected_sl = (entry + initial_risk * C.Dynamic_Thesis_Protect_Lock_R if type_ == POSITION_TYPE_BUY else entry - initial_risk * C.Dynamic_Thesis_Protect_Lock_R)
                if (type_ == POSITION_TYPE_BUY and protected_sl > sl) or (type_ == POSITION_TYPE_SELL and protected_sl < sl):
                    self.m_trade.PositionModify(ticket, NormalizeDouble(protected_sl, int(SymbolInfoInteger(_Symbol, SYMBOL_DIGITS))), tp)

    def Manage(self):
        if not C.Use_Entry_Model_Profit_Protection and not C.Use_Learned_Profit_Protection and not C.Use_Learned_Runner_Trailing and not C.Use_Partial_Runner:
            return
        tick = MqlTick()
        if not SymbolInfoTick(_Symbol, tick):
            return
        digits = int(SymbolInfoInteger(_Symbol, SYMBOL_DIGITS))
        total_positions = PositionsTotal()
        for i in range(0, total_positions):
            ticket = PositionGetTicket(i)
            if ticket == 0:
                continue
            if not PositionSelectByTicket(ticket):
                continue
            if PositionGetString(POSITION_SYMBOL) != _Symbol:
                continue
            if int(PositionGetInteger(POSITION_MAGIC)) != C.MagicNumber:
                continue
            type_ = int(PositionGetInteger(POSITION_TYPE))
            entry = PositionGetDouble(POSITION_PRICE_OPEN)
            sl = PositionGetDouble(POSITION_SL)
            tp = PositionGetDouble(POSITION_TP)
            initial_risk = self.ResolveInitialRisk(ticket, entry, sl)
            if entry <= 0.0 or sl <= 0.0 or initial_risk <= 0.0:
                continue
            current_price = (tick.bid if type_ == POSITION_TYPE_BUY else tick.ask)
            floating_r = 0.0
            if type_ == POSITION_TYPE_BUY:
                floating_r = (current_price - entry) / initial_risk
            elif type_ == POSITION_TYPE_SELL:
                floating_r = (entry - current_price) / initial_risk
            else:
                continue
            comment = PositionGetString(POSITION_COMMENT)
            metadata = self.PositionMetadata(comment)
            if C.Use_Partial_Runner and self.IsPartialRunner(comment):
                open_time_msc = PositionGetInteger(POSITION_TIME_MSC)
                state_key = self.PartialRunnerStateKey(ticket, open_time_msc)
                mae_key = state_key + "_MAE"
                adverse_r = MathMin(0.0, floating_r)
                if not GlobalVariableCheck(mae_key) or adverse_r < GlobalVariableGet(mae_key):
                    GlobalVariableSet(mae_key, adverse_r)
                partial_done = GlobalVariableCheck(state_key) and GlobalVariableGet(state_key) > 0.5
                base_rr = self.PartialRunnerBaseRR(comment)
                if not partial_done and base_rr > 0.0 and floating_r >= base_rr:
                    open_time = int(PositionGetInteger(POSITION_TIME))
                    bars_to_base = iBarShift(_Symbol, C.Trigger_Timeframe, open_time, False)
                    mae_r = (GlobalVariableGet(mae_key) if GlobalVariableCheck(mae_key) else 0.0)
                    post_entry_qualified = not C.Partial_Runner_Use_PostEntry_Qualification or (bars_to_base <= C.Partial_Runner_Max_Bars_To_Base and MathAbs(MathMin(0.0, mae_r)) <= C.Partial_Runner_Max_Adverse_R)
                    if not post_entry_qualified:
                        self.m_trade.SetExpertMagicNumber(int(C.MagicNumber))
                        self.m_trade.SetDeviationInPoints(C.Max_Deviation_Points)
                        if self.m_trade.PositionClose(ticket):
                            GlobalVariableDel(mae_key)
                            continue
                    total_volume = PositionGetDouble(POSITION_VOLUME)
                    partial_volume = self.NormalizePartialVolume(total_volume * C.Partial_Runner_Close_Percent / 100.0, total_volume)
                    if partial_volume > 0.0:
                        self.m_trade.SetExpertMagicNumber(int(C.MagicNumber))
                        self.m_trade.SetDeviationInPoints(C.Max_Deviation_Points)
                        margin_mode = int(AccountInfoInteger(ACCOUNT_MARGIN_MODE))
                        reduced = False
                        if margin_mode == ACCOUNT_MARGIN_MODE_RETAIL_HEDGING:
                            reduced = self.m_trade.PositionClosePartial(ticket, partial_volume)
                        else:
                            reduced = (self.m_trade.Sell(partial_volume, _Symbol, 0.0, 0.0, 0.0, "CAVB_PARTIAL") if type_ == POSITION_TYPE_BUY else self.m_trade.Buy(partial_volume, _Symbol, 0.0, 0.0, 0.0, "CAVB_PARTIAL"))
                        if reduced:
                            GlobalVariableSet(state_key, 1.0)
                            GlobalVariableDel(mae_key)
                            lock_r = C.Partial_Runner_Lock_R
                            if C.Partial_Runner_Use_Dynamic_Lock:
                                lock_r = MathMax(0.10, base_rr - C.Partial_Runner_Lock_Distance_From_Base_R)
                            lock_sl = (entry + initial_risk * lock_r if type_ == POSITION_TYPE_BUY else entry - initial_risk * lock_r)
                            self.m_trade.PositionModify(ticket, NormalizeDouble(lock_sl, digits), tp)
                            continue
            protected_sl = sl
            if C.Use_Entry_Model_Profit_Protection:
                model_trigger_r = 0.0
                model_lock_r = 0.0
                if StringFind(metadata, "ME") >= 0:
                    model_trigger_r = C.TPX_Protect_Trigger_R
                    model_lock_r = C.TPX_Protect_Lock_R
                    if StringLen(C.TPX_Protect_Allowed_Hours) > 0:
                        hour_marker = StringFind(metadata, "H")
                        signal_hour = int((int(StringToInteger(StringSubstr(metadata, hour_marker + 1, 2))) if hour_marker >= 0 else -1))
                        allowed = "," + C.TPX_Protect_Allowed_Hours + ","
                        allowed = allowed.replace(" ", "")
                        if signal_hour < 0 or StringFind(allowed, "," + IntegerToString(signal_hour) + ",") < 0:
                            model_trigger_r = 0.0
                elif StringFind(metadata, "MB") >= 0:
                    model_trigger_r = C.Compression_Protect_Trigger_R
                    model_lock_r = C.Compression_Protect_Lock_R
                elif StringFind(metadata, "MR") >= 0:
                    model_trigger_r = C.Compression_Retest_Protect_Trigger_R
                    model_lock_r = C.Compression_Retest_Protect_Lock_R
                    hour_marker = StringFind(metadata, "H")
                    signal_hour = int((int(StringToInteger(StringSubstr(metadata, hour_marker + 1, 2))) if hour_marker >= 0 else -1))
                    if (C.Compression_Retest_Protect_Direction == SIGNAL_LONG and type_ != POSITION_TYPE_BUY) or (C.Compression_Retest_Protect_Direction == SIGNAL_SHORT and type_ != POSITION_TYPE_SELL):
                        model_trigger_r = 0.0
                    if StringLen(C.Compression_Retest_Protect_Allowed_Hours) > 0:
                        allowed = "," + C.Compression_Retest_Protect_Allowed_Hours + ","
                        allowed = allowed.replace(" ", "")
                        if signal_hour < 0 or StringFind(allowed, "," + IntegerToString(signal_hour) + ",") < 0:
                            model_trigger_r = 0.0
                elif StringFind(metadata, "ML") >= 0:
                    model_trigger_r = C.Liquidity_Sweep_Reclaim_Protect_Trigger_R
                    model_lock_r = C.Liquidity_Sweep_Reclaim_Protect_Lock_R
                if model_trigger_r > 0.0 and model_lock_r >= 0.0 and model_lock_r < model_trigger_r and floating_r >= model_trigger_r:
                    model_sl = (entry + initial_risk * model_lock_r if type_ == POSITION_TYPE_BUY else entry - initial_risk * model_lock_r)
                    if (type_ == POSITION_TYPE_BUY and model_sl > protected_sl) or (type_ == POSITION_TYPE_SELL and model_sl < protected_sl):
                        protected_sl = model_sl
            if C.Use_Learned_Profit_Protection:
                trigger_r = C.Learned_Protect_Base_Trigger_R
                lock_r = C.Learned_Protect_Base_Lock_R
                _t1 = Ref(trigger_r)
                _t2 = Ref(lock_r)
                protection_valid = self.ResolveLearnedProtection(comment, _t1, _t2)
                trigger_r = _t1.v
                lock_r = _t2.v
                if C.Use_Hour15_Long_Expansion_Protection and type_ == POSITION_TYPE_BUY and StringFind(metadata, "X") >= 0:
                    trigger_r = C.Hour15_Long_Protect_Trigger_R
                    lock_r = C.Hour15_Long_Protect_Lock_R
                    protection_valid = trigger_r > 0.0 and lock_r >= 0.0 and lock_r < trigger_r
                if protection_valid and floating_r >= trigger_r:
                    static_sl = (entry + initial_risk * lock_r if type_ == POSITION_TYPE_BUY else entry - initial_risk * lock_r)
                    if (type_ == POSITION_TYPE_BUY and static_sl > protected_sl) or (type_ == POSITION_TYPE_SELL and static_sl < protected_sl):
                        protected_sl = static_sl
            runner_allowed = not C.Learned_Runner_Only_Strong or self.IsStrongRunner(comment)
            if C.Use_Learned_Runner_Trailing and runner_allowed and C.Learned_Runner_Trail_Start_R > 0.0 and C.Learned_Runner_Trail_Distance_R > 0.0 and floating_r >= C.Learned_Runner_Trail_Start_R:
                trail_lock_r = floating_r - C.Learned_Runner_Trail_Distance_R
                trail_sl = (entry + initial_risk * trail_lock_r if type_ == POSITION_TYPE_BUY else entry - initial_risk * trail_lock_r)
                if (type_ == POSITION_TYPE_BUY and trail_sl > protected_sl) or (type_ == POSITION_TYPE_SELL and trail_sl < protected_sl):
                    protected_sl = trail_sl
            protected_sl = NormalizeDouble(protected_sl, digits)
            if (type_ == POSITION_TYPE_BUY and protected_sl <= sl) or (type_ == POSITION_TYPE_SELL and protected_sl >= sl):
                continue
            self.m_trade.SetExpertMagicNumber(int(C.MagicNumber))
            self.m_trade.SetDeviationInPoints(C.Max_Deviation_Points)
            self.m_trade.PositionModify(ticket, protected_sl, tp)

