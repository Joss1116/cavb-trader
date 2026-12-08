"""Traducido automaticamente desde PaperExecution.mqh (CAVB v3). No editar a mano."""
import copy  # noqa: F401

from ..mql import *  # noqa: F401,F403
from ..types import *  # noqa: F401,F403
from ..config import C  # noqa: F401


class CAVBPaperExecution:
    def AdaptiveModelIndex(self, entry_model):
        if entry_model == "SUPERTREND_MACD":
            return 0
        if entry_model == "COMPRESSION_BREAKOUT":
            return 1
        if entry_model == "COMPRESSION_RETEST":
            return 2
        if entry_model == "TREND_PULLBACK_EXPANSION":
            return 3
        if entry_model == "LIQUIDITY_SWEEP_RECLAIM":
            return 4
        return 5

    def WeeklySegmentIndex(self, when, hour, direction, entry_model=""):
        value = MqlDateTime()
        value = TimeToStruct(when)
        if value.day_of_week < 1 or value.day_of_week > 5:
            return -1
        hour_index = int((0 if hour == 9 else ((1 if hour == 10 else ((2 if hour == 15 else -1))))))
        direction_index = int((0 if direction == SIGNAL_LONG else ((1 if direction == SIGNAL_SHORT else -1))))
        if hour_index < 0 or direction_index < 0:
            return -1
        base_index = int((value.day_of_week - 1) * 6 + hour_index * 2 + direction_index)
        if not C.Use_Adaptive_Model_Segment_Performance:
            return base_index
        return self.AdaptiveModelIndex(entry_model) * 30 + base_index

    def RecordAdaptiveSegmentResult(self, when, hour, direction, entry_model, result_r):
        if not C.Use_Adaptive_Weekly_Segment_Performance:
            return
        index = self.WeeklySegmentIndex(when, hour, direction, entry_model)
        if index < 0:
            return
        window = MathMax(1, MathMin(C.Adaptive_Segment_Window, 64))
        slot = int(self.m_segment_next[index])
        self.m_segment_results[index][slot] = result_r
        self.m_segment_next[index] = (slot + 1) % window
        if self.m_segment_counts[index] < window:
            self.m_segment_counts[index] += 1

    def StartThesisShadow(self, invalidation_price, invalidation_result_r):
        if not C.Log_Thesis_Decisions or self.m_initial_risk_price <= 0.0:
            return
        slot = -1
        for i in range(0, 32):
            if not self.m_thesis_shadow_active[i]:
                slot = i
                break
        if slot < 0:
            return
        remaining_bars = MathMax(1, self.m_max_bars_in_trade - self.m_thesis_exit_bars)
        audit_limit = MathMax(1, C.Dynamic_Thesis_Shadow_Max_Bars)
        self.m_thesis_shadow_active[slot] = True
        self.m_thesis_shadow_signal_id[slot] = self.m_signal_id
        self.m_thesis_shadow_direction[slot] = self.m_direction
        self.m_thesis_shadow_entry_time[slot] = self.m_entry_time
        self.m_thesis_shadow_invalidation_time[slot] = self.m_thesis_exit_time
        self.m_thesis_shadow_entry_price[slot] = self.m_entry_price
        self.m_thesis_shadow_invalidation_price[slot] = invalidation_price
        self.m_thesis_shadow_sl[slot] = self.m_original_sl
        self.m_thesis_shadow_tp[slot] = self.m_original_tp
        self.m_thesis_shadow_risk[slot] = self.m_initial_risk_price
        self.m_thesis_shadow_invalidation_r[slot] = invalidation_result_r
        self.m_thesis_shadow_score[slot] = self.m_thesis_exit_score
        self.m_thesis_shadow_bars[slot] = self.m_thesis_exit_bars
        self.m_thesis_shadow_horizon_bars[slot] = MathMin(remaining_bars, audit_limit)

    def ManageThesisShadows(self, tick, logger):
        for i in range(0, 32):
            if not self.m_thesis_shadow_active[i]:
                continue
            price = (tick.bid if self.m_thesis_shadow_direction[i] == SIGNAL_LONG else tick.ask)
            reason = ""
            exit_price = price
            if self.m_thesis_shadow_direction[i] == SIGNAL_LONG:
                if tick.bid <= self.m_thesis_shadow_sl[i]:
                    exit_price = self.m_thesis_shadow_sl[i]
                    reason = "ORIGINAL_STOP_LOSS"
                elif tick.bid >= self.m_thesis_shadow_tp[i]:
                    exit_price = self.m_thesis_shadow_tp[i]
                    reason = "ORIGINAL_TAKE_PROFIT"
            else:
                if tick.ask >= self.m_thesis_shadow_sl[i]:
                    exit_price = self.m_thesis_shadow_sl[i]
                    reason = "ORIGINAL_STOP_LOSS"
                elif tick.ask <= self.m_thesis_shadow_tp[i]:
                    exit_price = self.m_thesis_shadow_tp[i]
                    reason = "ORIGINAL_TAKE_PROFIT"
            bars_since = iBarShift(_Symbol, C.Trigger_Timeframe, self.m_thesis_shadow_invalidation_time[i], False)
            if reason == "" and bars_since >= self.m_thesis_shadow_horizon_bars[i]:
                reason = "ORIGINAL_HORIZON"
            if reason == "":
                continue
            counterfactual_r = ((exit_price - self.m_thesis_shadow_entry_price[i]) / self.m_thesis_shadow_risk[i] if self.m_thesis_shadow_direction[i] == SIGNAL_LONG else (self.m_thesis_shadow_entry_price[i] - exit_price) / self.m_thesis_shadow_risk[i])
            advantage_r = self.m_thesis_shadow_invalidation_r[i] - counterfactual_r
            quality = "NEUTRAL"
            if advantage_r > 0.10:
                quality = "GOOD_EXIT"
            elif advantage_r < -0.10:
                quality = "PREMATURE_EXIT"
            logger.ThesisDecision(self.m_thesis_shadow_signal_id[i], _Symbol, self.m_thesis_shadow_direction[i], self.m_thesis_shadow_entry_time[i], self.m_thesis_shadow_invalidation_time[i], TimeCurrent(), self.m_thesis_shadow_entry_price[i], self.m_thesis_shadow_invalidation_price[i], self.m_thesis_shadow_sl[i], self.m_thesis_shadow_tp[i], self.m_thesis_shadow_risk[i], self.m_thesis_shadow_invalidation_r[i], self.m_thesis_shadow_score[i], self.m_thesis_shadow_bars[i], exit_price, counterfactual_r, reason, advantage_r, quality)
            self.m_thesis_shadow_active[i] = False

    def StartTargetContinuationShadow(self, target_price, realized_target_r):
        if not C.Log_Target_Continuation or self.m_initial_risk_price <= 0.0:
            return
        slot = -1
        for i in range(0, 32):
            if not self.m_target_shadow_active[i]:
                slot = i
                break
        if slot < 0:
            return
        self.m_target_shadow_active[slot] = True
        self.m_target_shadow_signal_id[slot] = self.m_signal_id
        self.m_target_shadow_direction[slot] = self.m_direction
        self.m_target_shadow_entry_time[slot] = self.m_entry_time
        self.m_target_shadow_target_time[slot] = TimeCurrent()
        self.m_target_shadow_entry_price[slot] = self.m_entry_price
        self.m_target_shadow_target_price[slot] = target_price
        self.m_target_shadow_risk[slot] = self.m_initial_risk_price
        self.m_target_shadow_realized_r[slot] = realized_target_r
        self.m_target_shadow_max_r[slot] = realized_target_r
        self.m_target_shadow_min_r[slot] = realized_target_r
        self.m_target_shadow_grade[slot] = self.m_learned_quality_grade
        self.m_target_shadow_strength[slot] = self.m_learned_strength_tier
        self.m_target_shadow_mode[slot] = self.m_trade_management_mode
        self.m_target_shadow_hour[slot] = self.m_trigger_hour
        self.m_target_shadow_policy_125_state[slot] = 0
        self.m_target_shadow_policy_150_state[slot] = 0
        self.m_target_shadow_policy_200_state[slot] = 0
        self.m_target_shadow_policy_125_r[slot] = realized_target_r
        self.m_target_shadow_policy_150_r[slot] = realized_target_r
        self.m_target_shadow_policy_200_r[slot] = realized_target_r

    def ManageTargetContinuationShadows(self, tick, logger):
        horizon = MathMax(1, C.Target_Continuation_Audit_Bars)
        for i in range(0, 32):
            if not self.m_target_shadow_active[i]:
                continue
            price = (tick.bid if self.m_target_shadow_direction[i] == SIGNAL_LONG else tick.ask)
            current_r = ((price - self.m_target_shadow_entry_price[i]) / self.m_target_shadow_risk[i] if self.m_target_shadow_direction[i] == SIGNAL_LONG else (self.m_target_shadow_entry_price[i] - price) / self.m_target_shadow_risk[i])
            self.m_target_shadow_max_r[i] = MathMax(self.m_target_shadow_max_r[i], current_r)
            self.m_target_shadow_min_r[i] = MathMin(self.m_target_shadow_min_r[i], current_r)
            stop_125 = MathMax(0.10, self.m_target_shadow_realized_r[i] - 0.25)
            stop_150 = MathMax(0.10, self.m_target_shadow_realized_r[i] - 0.30)
            stop_200 = MathMax(0.10, self.m_target_shadow_realized_r[i] - 0.35)
            if self.m_target_shadow_policy_125_state[i] == 0:
                if current_r >= 1.25:
                    self.m_target_shadow_policy_125_state[i] = 1
                    self.m_target_shadow_policy_125_r[i] = 1.25
                elif current_r <= stop_125:
                    self.m_target_shadow_policy_125_state[i] = -1
                    self.m_target_shadow_policy_125_r[i] = stop_125
            if self.m_target_shadow_policy_150_state[i] == 0:
                if current_r >= 1.50:
                    self.m_target_shadow_policy_150_state[i] = 1
                    self.m_target_shadow_policy_150_r[i] = 1.50
                elif current_r <= stop_150:
                    self.m_target_shadow_policy_150_state[i] = -1
                    self.m_target_shadow_policy_150_r[i] = stop_150
            if self.m_target_shadow_policy_200_state[i] == 0:
                if current_r >= 2.00:
                    self.m_target_shadow_policy_200_state[i] = 1
                    self.m_target_shadow_policy_200_r[i] = 2.00
                elif current_r <= stop_200:
                    self.m_target_shadow_policy_200_state[i] = -1
                    self.m_target_shadow_policy_200_r[i] = stop_200
            bars_since = iBarShift(_Symbol, C.Trigger_Timeframe, self.m_target_shadow_target_time[i], False)
            if bars_since < horizon:
                continue
            if self.m_target_shadow_policy_125_state[i] == 0:
                self.m_target_shadow_policy_125_r[i] = current_r
            if self.m_target_shadow_policy_150_state[i] == 0:
                self.m_target_shadow_policy_150_r[i] = current_r
            if self.m_target_shadow_policy_200_state[i] == 0:
                self.m_target_shadow_policy_200_r[i] = current_r
            outcome_125 = ("TARGET" if self.m_target_shadow_policy_125_state[i] > 0 else (("STOP" if self.m_target_shadow_policy_125_state[i] < 0 else "HORIZON")))
            outcome_150 = ("TARGET" if self.m_target_shadow_policy_150_state[i] > 0 else (("STOP" if self.m_target_shadow_policy_150_state[i] < 0 else "HORIZON")))
            outcome_200 = ("TARGET" if self.m_target_shadow_policy_200_state[i] > 0 else (("STOP" if self.m_target_shadow_policy_200_state[i] < 0 else "HORIZON")))
            logger.TargetContinuation(self.m_target_shadow_signal_id[i], _Symbol, self.m_target_shadow_direction[i], self.m_target_shadow_entry_time[i], self.m_target_shadow_target_time[i], TimeCurrent(), self.m_target_shadow_entry_price[i], self.m_target_shadow_target_price[i], self.m_target_shadow_risk[i], self.m_target_shadow_realized_r[i], current_r, self.m_target_shadow_max_r[i], self.m_target_shadow_min_r[i], bars_since, outcome_125, self.m_target_shadow_policy_125_r[i], outcome_150, self.m_target_shadow_policy_150_r[i], outcome_200, self.m_target_shadow_policy_200_r[i], self.m_target_shadow_grade[i], self.m_target_shadow_strength[i], self.m_target_shadow_mode[i], self.m_target_shadow_hour[i])
            self.m_target_shadow_active[i] = False

    def AdaptiveModeIndex(self, mode):
        if StringFind(mode, "H9_FREQ") >= 0:
            return 0
        if StringFind(mode, "H9_POWER") >= 0:
            return 1
        if StringFind(mode, "H15_POWER") >= 0 or StringFind(mode, "H15_LATE") >= 0:
            return 2
        if StringFind(mode, "DEFENSIVE") >= 0:
            return 3
        return -1

    def RecordAdaptiveModeResult(self, mode, result_r):
        if not C.Use_Adaptive_Mode_Performance:
            return
        mode_index = self.AdaptiveModeIndex(mode)
        if mode_index < 0:
            return
        window = MathMax(1, MathMin(C.Adaptive_Mode_Window, 64))
        slot = int(self.m_mode_next[mode_index])
        self.m_mode_results[mode_index][slot] = result_r
        self.m_mode_next[mode_index] = (slot + 1) % window
        if self.m_mode_counts[mode_index] < window:
            self.m_mode_counts[mode_index] += 1

    def __init__(self):
        self.m_open = False
        self.m_signal_id = ""
        self.m_context_profile = ""
        self.m_direction = 0
        self.m_entry_time = 0
        self.m_entry_bar_time = 0
        self.m_entry_price = 0.0
        self.m_original_sl = 0.0
        self.m_original_tp = 0.0
        self.m_sl = 0.0
        self.m_tp = 0.0
        self.m_base_tp = 0.0
        self.m_volume = 0.0
        self.m_initial_volume = 0.0
        self.m_risk_money = 0.0
        self.m_initial_risk_price = 0.0
        self.m_mfe_r = 0.0
        self.m_mae_r = 0.0
        self.m_risk_reward_ratio = 0.0
        self.m_sl_buffer_atr = 0.0
        self.m_trade_management_mode = ""
        self.m_entry_model = ""
        self.m_trigger_hour = 0
        self.m_trigger_minute = 0
        self.m_risk_multiplier = 0.0
        self.m_learned_strength_score = 0.0
        self.m_learned_strength_tier = ""
        self.m_learned_context_score = 0.0
        self.m_learned_context_tier = ""
        self.m_learned_hostility_score = 0.0
        self.m_learned_hostility_tier = ""
        self.m_learned_conviction_score = 0.0
        self.m_learned_conviction_tier = ""
        self.m_learned_payoff_score = 0.0
        self.m_learned_quality_grade = ""
        self.m_learned_exit_profile = ""
        self.m_robust_quality_score = 0.0
        self.m_robust_quality_tier = ""
        self.m_setup_quality_score = 0.0
        self.m_scalping_opportunity_score = 0.0
        self.m_directional_di_separation = 0.0
        self.m_directional_rsi_bias = 0.0
        self.m_flow_context_score = 0.0
        self.m_trade_directional_momentum_atr = 0.0
        self.m_max_bars_in_trade = 0
        self.m_min_progress_r = 0.0
        self.m_partial_runner = False
        self.m_partial_taken = False
        self.m_partial_realized_r = 0.0
        self.m_runner_remaining_fraction = 0.0
        self.m_thesis_exit_requested = False
        self.m_thesis_exit_score = 0.0
        self.m_thesis_exit_bars = 0
        self.m_thesis_exit_time = 0
        self.m_thesis_shadow_active = [False for _ in range(32)]
        self.m_thesis_shadow_signal_id = ["" for _ in range(32)]
        self.m_thesis_shadow_direction = [0 for _ in range(32)]
        self.m_thesis_shadow_entry_time = [0 for _ in range(32)]
        self.m_thesis_shadow_invalidation_time = [0 for _ in range(32)]
        self.m_thesis_shadow_entry_price = [0.0 for _ in range(32)]
        self.m_thesis_shadow_invalidation_price = [0.0 for _ in range(32)]
        self.m_thesis_shadow_sl = [0.0 for _ in range(32)]
        self.m_thesis_shadow_tp = [0.0 for _ in range(32)]
        self.m_thesis_shadow_risk = [0.0 for _ in range(32)]
        self.m_thesis_shadow_invalidation_r = [0.0 for _ in range(32)]
        self.m_thesis_shadow_score = [0.0 for _ in range(32)]
        self.m_thesis_shadow_bars = [0 for _ in range(32)]
        self.m_thesis_shadow_horizon_bars = [0 for _ in range(32)]
        self.m_target_shadow_active = [False for _ in range(32)]
        self.m_target_shadow_signal_id = ["" for _ in range(32)]
        self.m_target_shadow_direction = [0 for _ in range(32)]
        self.m_target_shadow_entry_time = [0 for _ in range(32)]
        self.m_target_shadow_target_time = [0 for _ in range(32)]
        self.m_target_shadow_entry_price = [0.0 for _ in range(32)]
        self.m_target_shadow_target_price = [0.0 for _ in range(32)]
        self.m_target_shadow_risk = [0.0 for _ in range(32)]
        self.m_target_shadow_realized_r = [0.0 for _ in range(32)]
        self.m_target_shadow_max_r = [0.0 for _ in range(32)]
        self.m_target_shadow_min_r = [0.0 for _ in range(32)]
        self.m_target_shadow_grade = ["" for _ in range(32)]
        self.m_target_shadow_strength = ["" for _ in range(32)]
        self.m_target_shadow_mode = ["" for _ in range(32)]
        self.m_target_shadow_hour = [0 for _ in range(32)]
        self.m_target_shadow_policy_125_state = [0 for _ in range(32)]
        self.m_target_shadow_policy_150_state = [0 for _ in range(32)]
        self.m_target_shadow_policy_200_state = [0 for _ in range(32)]
        self.m_target_shadow_policy_125_r = [0.0 for _ in range(32)]
        self.m_target_shadow_policy_150_r = [0.0 for _ in range(32)]
        self.m_target_shadow_policy_200_r = [0.0 for _ in range(32)]
        self.m_open_count = 0
        self.m_close_count = 0
        self.m_daily_key = 0
        self.m_daily_open_count = 0
        self.m_last_closed_was_loss = False
        self.m_last_closed_date_key = 0
        self.m_last_closed_model = ""
        self.m_last_closed_direction = 0
        self.m_mode_results = [[0.0 for _ in range(64)] for _ in range(4)]
        self.m_mode_counts = [0 for _ in range(4)]
        self.m_mode_next = [0 for _ in range(4)]
        self.m_segment_results = [[0.0 for _ in range(64)] for _ in range(180)]
        self.m_segment_counts = [0 for _ in range(180)]
        self.m_segment_next = [0 for _ in range(180)]
        self.Reset()
        self.m_open_count = 0
        self.m_close_count = 0
        self.m_daily_key = 0
        self.m_daily_open_count = 0
        self.m_last_closed_was_loss = False
        self.m_last_closed_date_key = 0
        self.m_last_closed_model = ""
        self.m_last_closed_direction = SIGNAL_NONE
        self.m_mode_results = ArrayInitialize(self.m_mode_results, 0.0)
        self.m_mode_counts = ArrayInitialize(self.m_mode_counts, 0)
        self.m_mode_next = ArrayInitialize(self.m_mode_next, 0)
        self.m_segment_results = ArrayInitialize(self.m_segment_results, 0.0)
        self.m_segment_counts = ArrayInitialize(self.m_segment_counts, 0)
        self.m_segment_next = ArrayInitialize(self.m_segment_next, 0)
        self.m_thesis_shadow_active = ArrayInitialize(self.m_thesis_shadow_active, False)
        self.m_target_shadow_active = ArrayInitialize(self.m_target_shadow_active, False)

    def Reset(self):
        self.m_open = False
        self.m_signal_id = ""
        self.m_context_profile = ""
        self.m_direction = SIGNAL_NONE
        self.m_entry_time = 0
        self.m_entry_bar_time = 0
        self.m_entry_price = 0.0
        self.m_original_sl = 0.0
        self.m_original_tp = 0.0
        self.m_sl = 0.0
        self.m_tp = 0.0
        self.m_base_tp = 0.0
        self.m_volume = 0.0
        self.m_initial_volume = 0.0
        self.m_risk_money = 0.0
        self.m_initial_risk_price = 0.0
        self.m_mfe_r = 0.0
        self.m_mae_r = 0.0
        self.m_risk_reward_ratio = 0.0
        self.m_sl_buffer_atr = 0.0
        self.m_trade_management_mode = ""
        self.m_entry_model = ""
        self.m_trigger_hour = -1
        self.m_trigger_minute = -1
        self.m_risk_multiplier = 1.0
        self.m_learned_strength_score = 0.0
        self.m_learned_strength_tier = ""
        self.m_learned_context_score = 0.0
        self.m_learned_context_tier = ""
        self.m_learned_hostility_score = 0.0
        self.m_learned_hostility_tier = ""
        self.m_learned_conviction_score = 0.0
        self.m_learned_conviction_tier = ""
        self.m_learned_payoff_score = 0.0
        self.m_learned_quality_grade = ""
        self.m_learned_exit_profile = ""
        self.m_robust_quality_score = 0.0
        self.m_robust_quality_tier = ""
        self.m_setup_quality_score = 0.0
        self.m_scalping_opportunity_score = 0.0
        self.m_directional_di_separation = 0.0
        self.m_directional_rsi_bias = 0.0
        self.m_flow_context_score = 0.0
        self.m_trade_directional_momentum_atr = 0.0
        self.m_max_bars_in_trade = 0
        self.m_min_progress_r = 0.0
        self.m_partial_runner = False
        self.m_partial_taken = False
        self.m_partial_realized_r = 0.0
        self.m_runner_remaining_fraction = 1.0
        self.m_thesis_exit_requested = False
        self.m_thesis_exit_score = 0.0
        self.m_thesis_exit_bars = 0
        self.m_thesis_exit_time = 0

    def DateKey(self, when):
        value = MqlDateTime()
        value = TimeToStruct(when)
        return value.year * 10000 + value.mon * 100 + value.day

    def RefreshDailyCounter(self, when):
        current_key = self.DateKey(when)
        if current_key != self.m_daily_key:
            self.m_daily_key = current_key
            self.m_daily_open_count = 0

    def DailyTradeLimitPass(self, when, reason):
        reason.v = int(BLOCK_NONE)
        if C.Max_Paper_Trades_Per_Day <= 0:
            return True
        self.RefreshDailyCounter(when)
        if self.m_daily_open_count >= C.Max_Paper_Trades_Per_Day:
            reason.v = int(BLOCK_DAILY_TRADE_LIMIT)
            return False
        return True

    def ApplyRepeatedThesisRisk(self, when, signal, logger):
        if not C.Use_Repeated_Thesis_After_Loss_Dampening or not self.m_last_closed_was_loss or self.m_last_closed_date_key != self.DateKey(when) or signal.entry_model != self.m_last_closed_model or signal.direction != self.m_last_closed_direction:
            return
        signal.risk_multiplier *= MathMax(0.0, MathMin(1.0, C.Repeated_Thesis_After_Loss_Risk_Multiplier))
        logger.Event("INFO", "REPEATED_THESIS_AFTER_LOSS_DAMPENED", "signal_id=" + signal.signal_id + ";model=" + signal.entry_model + ";direction=" + CAVB_DirectionToString(signal.direction) + ";risk_multiplier=" + DoubleToString(signal.risk_multiplier, 3))

    def HasOpenPosition(self):
        return self.m_open

    def OpenCount(self):
        return self.m_open_count

    def CloseCount(self):
        return self.m_close_count

    def ReevaluateThesis(self, snapshot, logger):
        if not self.m_open or not snapshot.valid:
            return
        bars_held = iBarShift(_Symbol, C.Trigger_Timeframe, self.m_entry_bar_time, False)
        current_price = (snapshot.bid if self.m_direction == SIGNAL_LONG else snapshot.ask)
        floating_r = 0.0
        if self.m_initial_risk_price > 0.0:
            floating_r = ((current_price - self.m_entry_price) / self.m_initial_risk_price if self.m_direction == SIGNAL_LONG else (self.m_entry_price - current_price) / self.m_initial_risk_price)
        thesis_score = CAVB_DynamicThesisScore(snapshot, self.m_direction)
        lifecycle_decision = ("HOLD" if C.Use_Dynamic_Trade_Thesis else "OBSERVE_ONLY")
        if C.Use_Dynamic_Trade_Thesis and bars_held < C.Dynamic_Thesis_Min_Bars:
            lifecycle_decision = "WAIT_MIN_BARS"
        elif C.Use_Dynamic_Trade_Thesis and C.Dynamic_Thesis_Allow_Close and thesis_score <= C.Dynamic_Thesis_Invalidate_Score and floating_r <= C.Dynamic_Thesis_Close_Max_R:
            self.m_thesis_exit_requested = True
            self.m_thesis_exit_score = thesis_score
            self.m_thesis_exit_bars = bars_held
            self.m_thesis_exit_time = snapshot.time
            lifecycle_decision = "EXIT_REQUEST"
        elif C.Use_Dynamic_Trade_Thesis and thesis_score <= C.Dynamic_Thesis_Protect_Score and floating_r >= C.Dynamic_Thesis_Protect_Min_R:
            protected_sl = (self.m_entry_price + self.m_initial_risk_price * C.Dynamic_Thesis_Protect_Lock_R if self.m_direction == SIGNAL_LONG else self.m_entry_price - self.m_initial_risk_price * C.Dynamic_Thesis_Protect_Lock_R)
            if (self.m_direction == SIGNAL_LONG and protected_sl > self.m_sl) or (self.m_direction == SIGNAL_SHORT and protected_sl < self.m_sl):
                self.m_sl = protected_sl
                lifecycle_decision = "PROTECT"
        sl_distance_r = 0.0
        tp_distance_r = 0.0
        if self.m_initial_risk_price > 0.0:
            sl_distance_r = ((self.m_sl - self.m_entry_price) / self.m_initial_risk_price if self.m_direction == SIGNAL_LONG else (self.m_entry_price - self.m_sl) / self.m_initial_risk_price)
            tp_distance_r = ((self.m_tp - self.m_entry_price) / self.m_initial_risk_price if self.m_direction == SIGNAL_LONG else (self.m_entry_price - self.m_tp) / self.m_initial_risk_price)
        logger.TradeLifecycle(self.m_signal_id, snapshot.time, self.m_entry_model, self.m_direction, bars_held, current_price, floating_r, self.m_mfe_r, self.m_mae_r, thesis_score, lifecycle_decision, sl_distance_r, tp_distance_r, self.m_learned_quality_grade, self.m_robust_quality_score, self.m_context_profile, self.m_trigger_hour, snapshot)
        if C.Use_Dynamic_Trade_Thesis:
            logger.Event("INFO", "DYNAMIC_THESIS", "signal_id=" + self.m_signal_id + ";bars=" + IntegerToString(bars_held) + ";score=" + DoubleToString(thesis_score, 2) + ";floating_r=" + DoubleToString(floating_r, 3) + ";decision=" + lifecycle_decision)

    def ApplyAdaptiveModeRisk(self, snapshot, signal, logger):
        if C.Use_Adaptive_Mode_Performance:
            mode_index = self.AdaptiveModeIndex(signal.trade_management_mode)
            if mode_index >= 0 and self.m_mode_counts[mode_index] >= MathMax(1, C.Adaptive_Mode_Min_Samples):
                sum_r = 0.0
                gross_profit_r = 0.0
                gross_loss_r = 0.0
                count = int(self.m_mode_counts[mode_index])
                for i in range(0, count):
                    value = self.m_mode_results[mode_index][i]
                    sum_r += value
                    if value > 0.0:
                        gross_profit_r += value
                    else:
                        gross_loss_r -= value
                expectancy_r = sum_r / count
                profit_factor_r = (gross_profit_r / gross_loss_r if gross_loss_r > 0.0 else 99.0)
                bias = 1.0
                tier = "NEUTRAL"
                if expectancy_r <= C.Adaptive_Mode_Hostile_Expectancy_R:
                    bias = C.Adaptive_Mode_Hostile_Risk_Bias
                    tier = "HOSTILE"
                elif expectancy_r <= C.Adaptive_Mode_Weak_Expectancy_R:
                    bias = C.Adaptive_Mode_Weak_Risk_Bias
                    tier = "WEAK"
                elif expectancy_r >= C.Adaptive_Mode_Strong_Expectancy_R and profit_factor_r >= C.Adaptive_Mode_Strong_Min_PF:
                    bias = C.Adaptive_Mode_Strong_Risk_Bias
                    tier = "STRONG"
                signal.risk_multiplier *= bias
                if C.Learned_Max_Risk_Multiplier > 0.0:
                    signal.risk_multiplier = MathMin(signal.risk_multiplier, C.Learned_Max_Risk_Multiplier)
                logger.Event("INFO", "ADAPTIVE_MODE_RISK", "mode=" + signal.trade_management_mode + ";samples=" + IntegerToString(count) + ";expectancy_r=" + DoubleToString(expectancy_r, 4) + ";pf_r=" + DoubleToString(profit_factor_r, 3) + ";tier=" + tier + ";bias=" + DoubleToString(bias, 3))
        if not C.Use_Adaptive_Weekly_Segment_Performance:
            return
        segment_index = self.WeeklySegmentIndex(snapshot.time, snapshot.trigger_hour, signal.direction, signal.entry_model)
        if segment_index < 0 or self.m_segment_counts[segment_index] < MathMax(1, C.Adaptive_Segment_Min_Samples):
            return
        segment_count = int(self.m_segment_counts[segment_index])
        segment_sum = 0.0
        segment_gp = 0.0
        segment_gl = 0.0
        for j in range(0, segment_count):
            result = self.m_segment_results[segment_index][j]
            segment_sum += result
            if result > 0.0:
                segment_gp += result
            else:
                segment_gl -= result
        segment_expectancy = segment_sum / segment_count
        segment_pf = (segment_gp / segment_gl if segment_gl > 0.0 else 99.0)
        segment_bias = 1.0
        if segment_expectancy <= C.Adaptive_Segment_Hostile_Expectancy_R:
            segment_bias = C.Adaptive_Segment_Hostile_Risk_Bias
        elif segment_expectancy <= C.Adaptive_Segment_Weak_Expectancy_R:
            segment_bias = C.Adaptive_Segment_Weak_Risk_Bias
        elif segment_expectancy >= C.Adaptive_Segment_Strong_Expectancy_R and segment_pf >= C.Adaptive_Segment_Strong_Min_PF:
            segment_bias = C.Adaptive_Segment_Strong_Risk_Bias
        signal.risk_multiplier *= segment_bias
        if C.Learned_Max_Risk_Multiplier > 0.0:
            signal.risk_multiplier = MathMin(signal.risk_multiplier, C.Learned_Max_Risk_Multiplier)
        logger.Event("INFO", "ADAPTIVE_SEGMENT_RISK", "segment=" + IntegerToString(segment_index) + ";samples=" + IntegerToString(segment_count) + ";expectancy_r=" + DoubleToString(segment_expectancy, 4) + ";pf_r=" + DoubleToString(segment_pf, 3) + ";bias=" + DoubleToString(segment_bias, 3))

    def ResolveLearnedProtection(self, trigger_r, lock_r):
        trigger_r.v = C.Learned_Protect_Base_Trigger_R
        lock_r.v = C.Learned_Protect_Base_Lock_R
        continuation = StringFind(self.m_trade_management_mode, "_CONT") >= 0
        strong = self.m_learned_quality_grade == "A+" or StringFind(self.m_trade_management_mode, "POWER") >= 0 or StringFind(self.m_trade_management_mode, "_CONT_RUN") >= 0
        if continuation:
            trigger_r.v = C.Learned_Protect_Continuation_Trigger_R
            lock_r.v = C.Learned_Protect_Continuation_Lock_R
        if strong:
            trigger_r.v = MathMax(trigger_r.v, C.Learned_Protect_Strong_Trigger_R)
            lock_r.v = MathMax(lock_r.v, C.Learned_Protect_Strong_Lock_R)
        if C.Use_Hour15_Long_Expansion_Protection and self.m_direction == SIGNAL_LONG and StringFind(self.m_trade_management_mode, "_H15X") >= 0:
            trigger_r.v = C.Hour15_Long_Protect_Trigger_R
            lock_r.v = C.Hour15_Long_Protect_Lock_R
        if trigger_r.v <= 0.0 or lock_r.v < 0.0 or lock_r.v >= trigger_r.v:
            return False
        return True

    def Open(self, signal, risk, snapshot, logger):
        if self.m_open or not signal.valid or not risk.valid:
            return False
        self.m_open = True
        self.m_signal_id = signal.signal_id
        self.m_context_profile = signal.context_profile
        self.m_direction = signal.direction
        self.m_entry_time = TimeCurrent()
        self.m_entry_bar_time = snapshot.time
        self.m_entry_price = risk.entry_price
        self.m_sl = risk.stop_price
        self.m_tp = risk.take_profit_price
        self.m_original_sl = risk.stop_price
        self.m_original_tp = risk.take_profit_price
        self.m_volume = risk.volume
        self.m_initial_volume = risk.volume
        self.m_risk_money = risk.risk_money
        self.m_initial_risk_price = MathAbs(self.m_entry_price - self.m_sl)
        self.m_risk_reward_ratio = (signal.risk_reward_ratio if signal.risk_reward_ratio > 0.0 else C.Risk_Reward_Ratio)
        self.m_sl_buffer_atr = signal.sl_buffer_atr
        self.m_trade_management_mode = signal.trade_management_mode
        self.m_entry_model = signal.entry_model
        self.m_trigger_hour = snapshot.trigger_hour
        self.m_trigger_minute = snapshot.trigger_minute
        self.m_risk_multiplier = signal.risk_multiplier
        self.m_learned_strength_score = signal.learned_strength_score
        self.m_learned_strength_tier = signal.learned_strength_tier
        self.m_learned_context_score = signal.learned_context_score
        self.m_learned_context_tier = signal.learned_context_tier
        self.m_learned_hostility_score = signal.learned_hostility_score
        self.m_learned_hostility_tier = signal.learned_hostility_tier
        self.m_learned_conviction_score = signal.learned_conviction_score
        self.m_learned_conviction_tier = signal.learned_conviction_tier
        self.m_learned_payoff_score = signal.learned_payoff_score
        self.m_learned_quality_grade = signal.learned_quality_grade
        self.m_learned_exit_profile = signal.learned_exit_profile
        self.m_robust_quality_score = signal.robust_quality_score
        self.m_robust_quality_tier = signal.robust_quality_tier
        self.m_setup_quality_score = signal.setup_quality_score
        self.m_scalping_opportunity_score = signal.scalping_opportunity_score
        self.m_directional_di_separation = signal.directional_di_separation
        self.m_directional_rsi_bias = signal.directional_rsi_bias
        self.m_flow_context_score = signal.flow_context_score
        self.m_trade_directional_momentum_atr = signal.trade_directional_momentum_atr
        self.m_max_bars_in_trade = (signal.max_bars_in_trade if signal.max_bars_in_trade > 0 else C.Max_Bars_In_Trade)
        self.m_min_progress_r = signal.min_progress_r
        min_volume = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN)
        grade_allowed = signal.learned_quality_grade != "" and StringFind("," + C.Partial_Runner_Allowed_Quality_Grades + ",", "," + signal.learned_quality_grade + ",") >= 0
        strength_allowed = C.Partial_Runner_Allowed_Strength_Tiers == "" or (signal.learned_strength_tier != "" and StringFind("," + C.Partial_Runner_Allowed_Strength_Tiers + ",", "," + signal.learned_strength_tier + ",") >= 0)
        mode_allowed = not (C.Partial_Runner_Block_H9_Freq and StringFind(signal.trade_management_mode, "H9_FREQ") >= 0) and not (C.Partial_Runner_Block_H15_Late and StringFind(signal.trade_management_mode, "H15_LATE") >= 0)
        self.m_partial_runner = C.Use_Partial_Runner and grade_allowed and strength_allowed and mode_allowed and min_volume > 0.0 and risk.volume + 1e-8 >= min_volume * 2.0
        if self.m_partial_runner:
            self.m_base_tp = risk.take_profit_price
            base_rr = (signal.risk_reward_ratio if signal.risk_reward_ratio > 0.0 else risk.effective_rr)
            runner_rr = (C.Partial_Runner_Absolute_Target_R if C.Partial_Runner_Absolute_Target_R > 0.0 else MathMin(C.Partial_Runner_Max_RR, base_rr * C.Partial_Runner_Extended_RR_Multiplier))
            self.m_tp = (self.m_entry_price + self.m_initial_risk_price * runner_rr if signal.direction == SIGNAL_LONG else self.m_entry_price - self.m_initial_risk_price * runner_rr)
            self.m_tp = CAVB_NormalizePrice(_Symbol, self.m_tp)
        self.RefreshDailyCounter(snapshot.time)
        self.m_open_count += 1
        self.m_daily_open_count += 1
        logger.Event("INFO", "PAPER_OPEN", "signal_id=" + self.m_signal_id + ";direction=" + CAVB_DirectionToString(self.m_direction))
        return True

    def Manage(self, logger):
        tick = MqlTick()
        if not SymbolInfoTick(_Symbol, tick):
            return
        self.ManageThesisShadows(tick, logger)
        self.ManageTargetContinuationShadows(tick, logger)
        if not self.m_open:
            return
        bars_held = 0
        entry_shift = iBarShift(_Symbol, C.Trigger_Timeframe, self.m_entry_bar_time, False)
        if entry_shift >= 0:
            bars_held = entry_shift
        current_exit_price = 0.0
        if self.m_direction == SIGNAL_LONG:
            current_exit_price = tick.bid
        elif self.m_direction == SIGNAL_SHORT:
            current_exit_price = tick.ask
        floating_r = 0.0
        if self.m_initial_risk_price > 0.0 and current_exit_price > 0.0:
            if self.m_direction == SIGNAL_LONG:
                floating_r = (current_exit_price - self.m_entry_price) / self.m_initial_risk_price
            else:
                floating_r = (self.m_entry_price - current_exit_price) / self.m_initial_risk_price
            if floating_r > self.m_mfe_r:
                self.m_mfe_r = floating_r
            if floating_r < self.m_mae_r:
                self.m_mae_r = floating_r
        if C.Use_Breakeven and self.m_initial_risk_price > 0.0 and floating_r >= C.Breakeven_Trigger_R:
            if self.m_direction == SIGNAL_LONG:
                protected_sl = self.m_entry_price + self.m_initial_risk_price * C.Breakeven_Offset_R
                if protected_sl > self.m_sl:
                    self.m_sl = protected_sl
                    logger.Event("INFO", "PAPER_BREAKEVEN", "signal_id=" + self.m_signal_id + ";sl=" + DoubleToString(self.m_sl, _Digits))
            elif self.m_direction == SIGNAL_SHORT:
                protected_sl = self.m_entry_price - self.m_initial_risk_price * C.Breakeven_Offset_R
                if protected_sl < self.m_sl:
                    self.m_sl = protected_sl
                    logger.Event("INFO", "PAPER_BREAKEVEN", "signal_id=" + self.m_signal_id + ";sl=" + DoubleToString(self.m_sl, _Digits))
        if self.m_partial_runner and not self.m_partial_taken and self.m_initial_risk_price > 0.0:
            base_target_hit = (self.m_direction == SIGNAL_LONG and current_exit_price >= self.m_base_tp) or (self.m_direction == SIGNAL_SHORT and current_exit_price <= self.m_base_tp)
            if base_target_hit:
                post_entry_qualified = not C.Partial_Runner_Use_PostEntry_Qualification or (bars_held <= C.Partial_Runner_Max_Bars_To_Base and MathAbs(MathMin(0.0, self.m_mae_r)) <= C.Partial_Runner_Max_Adverse_R)
                if not post_entry_qualified:
                    self.m_tp = self.m_base_tp
                    logger.Event("INFO", "PAPER_RUNNER_REJECTED", "signal_id=" + self.m_signal_id + ";bars_to_base=" + IntegerToString(bars_held) + ";mae_r=" + DoubleToString(self.m_mae_r, 3))
                else:
                    min_volume = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN)
                    step = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP)
                    partial_volume = (MathFloor((self.m_initial_volume * C.Partial_Runner_Close_Percent / 100.0) / step + 1e-8) * step if step > 0.0 else 0.0)
                    partial_volume = NormalizeDouble(partial_volume, 8)
                    if partial_volume >= min_volume and self.m_initial_volume - partial_volume >= min_volume - 1e-8:
                        closed_fraction = partial_volume / self.m_initial_volume
                        base_rr = MathAbs(self.m_base_tp - self.m_entry_price) / self.m_initial_risk_price
                        self.m_partial_realized_r = closed_fraction * base_rr
                        self.m_runner_remaining_fraction = 1.0 - closed_fraction
                        self.m_volume = self.m_initial_volume - partial_volume
                        self.m_partial_taken = True
                        lock_r = C.Partial_Runner_Lock_R
                        if C.Partial_Runner_Use_Dynamic_Lock:
                            base_rr = MathAbs(self.m_base_tp - self.m_entry_price) / self.m_initial_risk_price
                            lock_r = MathMax(0.10, base_rr - C.Partial_Runner_Lock_Distance_From_Base_R)
                        lock_sl = (self.m_entry_price + self.m_initial_risk_price * lock_r if self.m_direction == SIGNAL_LONG else self.m_entry_price - self.m_initial_risk_price * lock_r)
                        if (self.m_direction == SIGNAL_LONG and lock_sl > self.m_sl) or (self.m_direction == SIGNAL_SHORT and lock_sl < self.m_sl):
                            self.m_sl = lock_sl
                        logger.Event("INFO", "PAPER_PARTIAL_RUNNER", "signal_id=" + self.m_signal_id + ";closed_fraction=" + DoubleToString(closed_fraction, 3) + ";base_rr=" + DoubleToString(base_rr, 3) + ";remaining_volume=" + DoubleToString(self.m_volume, 2))
        if C.Use_Entry_Model_Profit_Protection and self.m_initial_risk_price > 0.0:
            model_trigger_r = 0.0
            model_lock_r = 0.0
            if self.m_entry_model == "TREND_PULLBACK_EXPANSION":
                model_trigger_r = C.TPX_Protect_Trigger_R
                model_lock_r = C.TPX_Protect_Lock_R
                if StringLen(C.TPX_Protect_Allowed_Hours) > 0:
                    allowed = "," + C.TPX_Protect_Allowed_Hours + ","
                    allowed = allowed.replace(" ", "")
                    if StringFind(allowed, "," + IntegerToString(self.m_trigger_hour) + ",") < 0:
                        model_trigger_r = 0.0
            elif self.m_entry_model == "COMPRESSION_BREAKOUT":
                model_trigger_r = C.Compression_Protect_Trigger_R
                model_lock_r = C.Compression_Protect_Lock_R
            elif self.m_entry_model == "COMPRESSION_RETEST":
                model_trigger_r = C.Compression_Retest_Protect_Trigger_R
                model_lock_r = C.Compression_Retest_Protect_Lock_R
                if C.Compression_Retest_Protect_Direction != SIGNAL_NONE and self.m_direction != C.Compression_Retest_Protect_Direction:
                    model_trigger_r = 0.0
                if StringLen(C.Compression_Retest_Protect_Allowed_Hours) > 0:
                    allowed = "," + C.Compression_Retest_Protect_Allowed_Hours + ","
                    allowed = allowed.replace(" ", "")
                    if StringFind(allowed, "," + IntegerToString(self.m_trigger_hour) + ",") < 0:
                        model_trigger_r = 0.0
            elif self.m_entry_model == "LIQUIDITY_SWEEP_RECLAIM":
                model_trigger_r = C.Liquidity_Sweep_Reclaim_Protect_Trigger_R
                model_lock_r = C.Liquidity_Sweep_Reclaim_Protect_Lock_R
            if model_trigger_r > 0.0 and model_lock_r >= 0.0 and model_lock_r < model_trigger_r and self.m_mfe_r >= model_trigger_r:
                protected_sl = (self.m_entry_price + self.m_initial_risk_price * model_lock_r if self.m_direction == SIGNAL_LONG else self.m_entry_price - self.m_initial_risk_price * model_lock_r)
                if (self.m_direction == SIGNAL_LONG and protected_sl > self.m_sl) or (self.m_direction == SIGNAL_SHORT and protected_sl < self.m_sl):
                    self.m_sl = protected_sl
                    logger.Event("INFO", "PAPER_MODEL_PROTECT", "signal_id=" + self.m_signal_id + ";model=" + self.m_entry_model + ";trigger_r=" + DoubleToString(model_trigger_r, 2) + ";lock_r=" + DoubleToString(model_lock_r, 2))
        if C.Use_Learned_Profit_Protection and self.m_initial_risk_price > 0.0:
            protect_trigger_r = 0.0
            protect_lock_r = 0.0
            _t1 = Ref(protect_trigger_r)
            _t2 = Ref(protect_lock_r)
            _t3 = self.ResolveLearnedProtection(_t1, _t2) and self.m_mfe_r >= protect_trigger_r
            protect_trigger_r = _t1.v
            protect_lock_r = _t2.v
            if _t3:
                if self.m_direction == SIGNAL_LONG:
                    protected_sl = self.m_entry_price + self.m_initial_risk_price * protect_lock_r
                    if protected_sl > self.m_sl:
                        self.m_sl = protected_sl
                        logger.Event("INFO", "PAPER_LEARNED_PROTECT", "signal_id=" + self.m_signal_id + ";trigger_r=" + DoubleToString(protect_trigger_r, 2) + ";lock_r=" + DoubleToString(protect_lock_r, 2) + ";sl=" + DoubleToString(self.m_sl, _Digits))
                elif self.m_direction == SIGNAL_SHORT:
                    protected_sl = self.m_entry_price - self.m_initial_risk_price * protect_lock_r
                    if protected_sl < self.m_sl:
                        self.m_sl = protected_sl
                        logger.Event("INFO", "PAPER_LEARNED_PROTECT", "signal_id=" + self.m_signal_id + ";trigger_r=" + DoubleToString(protect_trigger_r, 2) + ";lock_r=" + DoubleToString(protect_lock_r, 2) + ";sl=" + DoubleToString(self.m_sl, _Digits))
        runner_signal = self.m_learned_quality_grade == "A+" or self.m_learned_exit_profile == "RUNNER" or StringFind(self.m_trade_management_mode, "_CONT_RUN") >= 0
        if C.Use_Learned_Runner_Trailing and self.m_initial_risk_price > 0.0 and (not C.Learned_Runner_Only_Strong or runner_signal) and C.Learned_Runner_Trail_Start_R > 0.0 and C.Learned_Runner_Trail_Distance_R > 0.0 and floating_r >= C.Learned_Runner_Trail_Start_R:
            trail_lock_r = floating_r - C.Learned_Runner_Trail_Distance_R
            if self.m_direction == SIGNAL_LONG:
                trail_sl = self.m_entry_price + self.m_initial_risk_price * trail_lock_r
                if trail_sl > self.m_sl:
                    self.m_sl = trail_sl
            elif self.m_direction == SIGNAL_SHORT:
                trail_sl = self.m_entry_price - self.m_initial_risk_price * trail_lock_r
                if trail_sl < self.m_sl:
                    self.m_sl = trail_sl
        exit_price = 0.0
        exit_reason = ""
        if self.m_direction == SIGNAL_LONG:
            if tick.bid <= self.m_sl:
                exit_price = self.m_sl
                exit_reason = "STOP_LOSS"
            elif tick.bid >= self.m_tp:
                exit_price = self.m_tp
                exit_reason = "TAKE_PROFIT"
        elif self.m_direction == SIGNAL_SHORT:
            if tick.ask >= self.m_sl:
                exit_price = self.m_sl
                exit_reason = "STOP_LOSS"
            elif tick.ask <= self.m_tp:
                exit_price = self.m_tp
                exit_reason = "TAKE_PROFIT"
        if exit_reason == "" and C.Use_Time_Stop and self.m_max_bars_in_trade > 0 and bars_held >= self.m_max_bars_in_trade and floating_r < self.m_min_progress_r:
            exit_price = current_exit_price
            exit_reason = "TIME_STOP"
        if exit_reason == "" and self.m_thesis_exit_requested:
            exit_price = current_exit_price
            exit_reason = "THESIS_INVALIDATED"
        if exit_reason == "":
            return
        result_r = 0.0
        if self.m_initial_risk_price > 0.0:
            if self.m_direction == SIGNAL_LONG:
                result_r = (exit_price - self.m_entry_price) / self.m_initial_risk_price
            else:
                result_r = (self.m_entry_price - exit_price) / self.m_initial_risk_price
        if self.m_partial_taken:
            result_r = self.m_partial_realized_r + self.m_runner_remaining_fraction * result_r
        if exit_reason == "THESIS_INVALIDATED":
            self.StartThesisShadow(exit_price, result_r)
        if exit_reason == "TAKE_PROFIT":
            self.StartTargetContinuationShadow(exit_price, result_r)
        logger.PaperTrade(self.m_signal_id, self.m_context_profile, _Symbol, self.m_direction, self.m_entry_time, TimeCurrent(), self.m_entry_price, exit_price, self.m_sl, self.m_tp, self.m_volume, self.m_risk_money, self.m_risk_reward_ratio, self.m_sl_buffer_atr, self.m_trade_management_mode, self.m_entry_model, self.m_trigger_hour, self.m_trigger_minute, self.m_risk_multiplier, self.m_learned_strength_score, self.m_learned_strength_tier, self.m_learned_context_score, self.m_learned_context_tier, self.m_learned_hostility_score, self.m_learned_hostility_tier, self.m_learned_conviction_score, self.m_learned_conviction_tier, self.m_learned_payoff_score, self.m_learned_quality_grade, self.m_learned_exit_profile, self.m_robust_quality_score, self.m_robust_quality_tier, self.m_setup_quality_score, self.m_scalping_opportunity_score, self.m_directional_di_separation, self.m_directional_rsi_bias, self.m_flow_context_score, self.m_trade_directional_momentum_atr, result_r, exit_reason, bars_held, self.m_mfe_r, self.m_mae_r)
        logger.Event("INFO", "PAPER_CLOSE", "signal_id=" + self.m_signal_id + ";result_r=" + DoubleToString(result_r, 4) + ";reason=" + exit_reason)
        self.RecordAdaptiveModeResult(self.m_trade_management_mode, result_r)
        self.RecordAdaptiveSegmentResult(self.m_entry_time, self.m_trigger_hour, self.m_direction, self.m_entry_model, result_r)
        self.m_last_closed_was_loss = result_r < 0.0
        self.m_last_closed_date_key = self.DateKey(TimeCurrent())
        self.m_last_closed_model = self.m_entry_model
        self.m_last_closed_direction = self.m_direction
        self.m_close_count += 1
        self.Reset()

