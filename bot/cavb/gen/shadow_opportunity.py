"""Traducido automaticamente desde ShadowOpportunity.mqh (CAVB v3). No editar a mano."""
import copy  # noqa: F401

from ..mql import *  # noqa: F401,F403
from ..types import *  # noqa: F401,F403
from ..config import C  # noqa: F401


class CAVBShadowOpportunity:
    def DateKey(self, when):
        value = MqlDateTime()
        value = TimeToStruct(when)
        return value.year * 10000 + value.mon * 100 + value.day

    def RefreshDailyCounter(self, when):
        current_key = self.DateKey(when)
        if current_key != self.m_daily_key:
            self.m_daily_key = current_key
            self.m_daily_open_count = 0

    def ResetSlot(self, index):
        self.m_open[index] = False
        self.m_signal_id[index] = ""
        self.m_block_reason[index] = ""
        self.m_context_profile[index] = ""
        self.m_entry_model[index] = ""
        self.m_direction[index] = SIGNAL_NONE
        self.m_entry_time[index] = 0
        self.m_entry_bar_time[index] = 0
        self.m_entry_price[index] = 0.0
        self.m_sl[index] = 0.0
        self.m_tp[index] = 0.0
        self.m_initial_risk_price[index] = 0.0
        self.m_mfe_r[index] = 0.0
        self.m_mae_r[index] = 0.0
        self.m_risk_reward_ratio[index] = 0.0
        self.m_risk_multiplier[index] = 1.0
        self.m_setup_quality_score[index] = 0.0
        self.m_scalping_score[index] = 0.0
        self.m_directional_di_separation[index] = 0.0
        self.m_trade_directional_momentum_atr[index] = 0.0
        self.m_trade_management_mode[index] = ""
        self.m_trigger_hour[index] = 0
        self.m_max_bars[index] = 0
        self.m_adx[index] = 0.0
        self.m_tick_volume_ratio[index] = 0.0
        self.m_range_compression_ratio[index] = 0.0
        self.m_bollinger_width_atr[index] = 0.0
        self.m_ema_alignment_score[index] = 0.0
        self.m_market_structure_score[index] = 0.0
        self.m_breakout_distance_atr[index] = 0.0
        self.m_expansion_atr[index] = 0.0
        self.m_compression_protected[index] = False
        self.m_compression_partial_taken[index] = False
        self.m_realized_result_r[index] = 0.0
        self.m_remaining_fraction[index] = 1.0

    def FindFreeSlot(self):
        total = ArraySize(self.m_open)
        for i in range(0, total):
            if not self.m_open[i]:
                return i
        return -1

    def AlreadyOpen(self, signal_id):
        total = ArraySize(self.m_open)
        for i in range(0, total):
            if self.m_open[i] and self.m_signal_id[i] == signal_id:
                return True
        return False

    def __init__(self):
        self.m_open = []
        self.m_signal_id = []
        self.m_block_reason = []
        self.m_context_profile = []
        self.m_entry_model = []
        self.m_direction = []
        self.m_entry_time = []
        self.m_entry_bar_time = []
        self.m_entry_price = []
        self.m_sl = []
        self.m_tp = []
        self.m_initial_risk_price = []
        self.m_mfe_r = []
        self.m_mae_r = []
        self.m_risk_reward_ratio = []
        self.m_risk_multiplier = []
        self.m_setup_quality_score = []
        self.m_scalping_score = []
        self.m_directional_di_separation = []
        self.m_trade_directional_momentum_atr = []
        self.m_trade_management_mode = []
        self.m_trigger_hour = []
        self.m_max_bars = []
        self.m_adx = []
        self.m_tick_volume_ratio = []
        self.m_range_compression_ratio = []
        self.m_bollinger_width_atr = []
        self.m_ema_alignment_score = []
        self.m_market_structure_score = []
        self.m_breakout_distance_atr = []
        self.m_expansion_atr = []
        self.m_compression_protected = []
        self.m_compression_partial_taken = []
        self.m_realized_result_r = []
        self.m_remaining_fraction = []
        self.m_daily_key = 0
        self.m_daily_open_count = 0
        self.m_daily_key = 0
        self.m_daily_open_count = 0

    def Init(self):
        slots = MathMax(1, C.Shadow_Max_Open_Opportunities)
        ArrayResize(self.m_open, slots)
        ArrayResize(self.m_signal_id, slots)
        ArrayResize(self.m_block_reason, slots)
        ArrayResize(self.m_context_profile, slots)
        ArrayResize(self.m_entry_model, slots)
        ArrayResize(self.m_direction, slots)
        ArrayResize(self.m_entry_time, slots)
        ArrayResize(self.m_entry_bar_time, slots)
        ArrayResize(self.m_entry_price, slots)
        ArrayResize(self.m_sl, slots)
        ArrayResize(self.m_tp, slots)
        ArrayResize(self.m_initial_risk_price, slots)
        ArrayResize(self.m_mfe_r, slots)
        ArrayResize(self.m_mae_r, slots)
        ArrayResize(self.m_risk_reward_ratio, slots)
        ArrayResize(self.m_risk_multiplier, slots)
        ArrayResize(self.m_setup_quality_score, slots)
        ArrayResize(self.m_scalping_score, slots)
        ArrayResize(self.m_directional_di_separation, slots)
        ArrayResize(self.m_trade_directional_momentum_atr, slots)
        ArrayResize(self.m_trade_management_mode, slots)
        ArrayResize(self.m_trigger_hour, slots)
        ArrayResize(self.m_max_bars, slots)
        ArrayResize(self.m_adx, slots)
        ArrayResize(self.m_tick_volume_ratio, slots)
        ArrayResize(self.m_range_compression_ratio, slots)
        ArrayResize(self.m_bollinger_width_atr, slots)
        ArrayResize(self.m_ema_alignment_score, slots)
        ArrayResize(self.m_market_structure_score, slots)
        ArrayResize(self.m_breakout_distance_atr, slots)
        ArrayResize(self.m_expansion_atr, slots)
        ArrayResize(self.m_compression_protected, slots)
        ArrayResize(self.m_compression_partial_taken, slots)
        ArrayResize(self.m_realized_result_r, slots)
        ArrayResize(self.m_remaining_fraction, slots)
        for i in range(0, slots):
            self.ResetSlot(i)

    def TrackRejected(self, snapshot, signal, risk, reason):
        if not C.Use_Shadow_Opportunity_Logger or not snapshot.valid:
            return False
        if C.Shadow_Only_Rejected_With_Direction and signal.direction == SIGNAL_NONE:
            return False
        if signal.direction == SIGNAL_NONE or not risk.valid:
            return False
        self.RefreshDailyCounter(snapshot.time)
        if C.Shadow_Max_Opportunities_Per_Day > 0 and self.m_daily_open_count >= C.Shadow_Max_Opportunities_Per_Day:
            return False
        signal_id = signal.signal_id
        if signal_id == "":
            signal_id = CAVB_BuildSignalId(_Symbol, snapshot.time, signal.direction) + "_SHADOW_" + CAVB_BlockReasonToString(reason)
        if self.AlreadyOpen(signal_id):
            return False
        slot = self.FindFreeSlot()
        if slot < 0:
            return False
        self.m_open[slot] = True
        self.m_signal_id[slot] = signal_id
        self.m_block_reason[slot] = CAVB_BlockReasonToString(reason)
        self.m_context_profile[slot] = signal.context_profile
        self.m_entry_model[slot] = signal.entry_model
        self.m_direction[slot] = signal.direction
        self.m_entry_time[slot] = TimeCurrent()
        self.m_entry_bar_time[slot] = snapshot.time
        self.m_entry_price[slot] = risk.entry_price
        self.m_sl[slot] = risk.stop_price
        self.m_tp[slot] = risk.take_profit_price
        self.m_initial_risk_price[slot] = MathAbs(risk.entry_price - risk.stop_price)
        self.m_mfe_r[slot] = 0.0
        self.m_mae_r[slot] = 0.0
        self.m_risk_reward_ratio[slot] = risk.effective_rr
        self.m_risk_multiplier[slot] = signal.risk_multiplier
        self.m_setup_quality_score[slot] = signal.setup_quality_score
        self.m_scalping_score[slot] = signal.scalping_opportunity_score
        self.m_directional_di_separation[slot] = signal.directional_di_separation
        self.m_trade_directional_momentum_atr[slot] = signal.trade_directional_momentum_atr
        self.m_trade_management_mode[slot] = signal.trade_management_mode
        self.m_trigger_hour[slot] = snapshot.trigger_hour
        self.m_max_bars[slot] = signal.max_bars_in_trade
        self.m_adx[slot] = snapshot.adx_trigger
        self.m_tick_volume_ratio[slot] = snapshot.tick_volume_ratio
        self.m_range_compression_ratio[slot] = snapshot.range_compression_ratio
        self.m_bollinger_width_atr[slot] = snapshot.bollinger_width_atr
        self.m_ema_alignment_score[slot] = snapshot.ema_alignment_score
        self.m_market_structure_score[slot] = snapshot.market_structure_score
        self.m_breakout_distance_atr[slot] = snapshot.breakout_distance_atr
        self.m_expansion_atr[slot] = snapshot.expansion_atr
        self.m_compression_protected[slot] = False
        self.m_compression_partial_taken[slot] = False
        self.m_realized_result_r[slot] = 0.0
        self.m_remaining_fraction[slot] = 1.0
        self.m_daily_open_count += 1
        return True

    def Manage(self, logger):
        if not C.Use_Shadow_Opportunity_Logger:
            return
        tick = MqlTick()
        if not SymbolInfoTick(_Symbol, tick):
            return
        total = ArraySize(self.m_open)
        for i in range(0, total):
            if not self.m_open[i]:
                continue
            bars_held = 0
            entry_shift = iBarShift(_Symbol, C.Trigger_Timeframe, self.m_entry_bar_time[i], False)
            if entry_shift >= 0:
                bars_held = entry_shift
            current_exit_price = 0.0
            if self.m_direction[i] == SIGNAL_LONG:
                current_exit_price = tick.bid
            elif self.m_direction[i] == SIGNAL_SHORT:
                current_exit_price = tick.ask
            floating_r = 0.0
            if self.m_initial_risk_price[i] > 0.0 and current_exit_price > 0.0:
                if self.m_direction[i] == SIGNAL_LONG:
                    floating_r = (current_exit_price - self.m_entry_price[i]) / self.m_initial_risk_price[i]
                else:
                    floating_r = (self.m_entry_price[i] - current_exit_price) / self.m_initial_risk_price[i]
                if floating_r > self.m_mfe_r[i]:
                    self.m_mfe_r[i] = floating_r
                if floating_r < self.m_mae_r[i]:
                    self.m_mae_r[i] = floating_r
                if C.Compression_Shadow_Use_Profit_Protection and self.m_entry_model[i] == "COMPRESSION_BREAKOUT" and not self.m_compression_protected[i] and floating_r >= C.Compression_Shadow_Protect_Trigger_R:
                    protected_price = (self.m_entry_price[i] + self.m_initial_risk_price[i] * C.Compression_Shadow_Protect_Lock_R if self.m_direction[i] == SIGNAL_LONG else self.m_entry_price[i] - self.m_initial_risk_price[i] * C.Compression_Shadow_Protect_Lock_R)
                    if self.m_direction[i] == SIGNAL_LONG:
                        self.m_sl[i] = MathMax(self.m_sl[i], protected_price)
                    else:
                        self.m_sl[i] = MathMin(self.m_sl[i], protected_price)
                    self.m_compression_protected[i] = True
                if C.Compression_Shadow_Use_Partial and self.m_entry_model[i] == "COMPRESSION_BREAKOUT" and not self.m_compression_partial_taken[i] and floating_r >= C.Compression_Shadow_Partial_Trigger_R:
                    close_fraction = MathMax(0.0, MathMin(1.0, C.Compression_Shadow_Partial_Close_Percent / 100.0))
                    self.m_realized_result_r[i] += close_fraction * C.Compression_Shadow_Partial_Trigger_R
                    self.m_remaining_fraction[i] = 1.0 - close_fraction
                    self.m_compression_partial_taken[i] = True
            exit_price = 0.0
            exit_reason = ""
            if self.m_direction[i] == SIGNAL_LONG:
                if tick.bid <= self.m_sl[i]:
                    exit_price = self.m_sl[i]
                    exit_reason = "STOP_LOSS"
                elif tick.bid >= self.m_tp[i]:
                    exit_price = self.m_tp[i]
                    exit_reason = "TAKE_PROFIT"
            elif self.m_direction[i] == SIGNAL_SHORT:
                if tick.ask >= self.m_sl[i]:
                    exit_price = self.m_sl[i]
                    exit_reason = "STOP_LOSS"
                elif tick.ask <= self.m_tp[i]:
                    exit_price = self.m_tp[i]
                    exit_reason = "TAKE_PROFIT"
            max_bars = int((self.m_max_bars[i] if self.m_max_bars[i] > 0 else ((C.Shadow_Max_Bars_In_Trade if C.Shadow_Max_Bars_In_Trade > 0 else C.Max_Bars_In_Trade))))
            if exit_reason == "" and max_bars > 0 and bars_held >= max_bars:
                exit_price = current_exit_price
                exit_reason = "TIME_STOP"
            if exit_reason == "":
                continue
            result_r = 0.0
            if self.m_initial_risk_price[i] > 0.0:
                if self.m_direction[i] == SIGNAL_LONG:
                    result_r = (exit_price - self.m_entry_price[i]) / self.m_initial_risk_price[i]
                else:
                    result_r = (self.m_entry_price[i] - exit_price) / self.m_initial_risk_price[i]
            result_r = self.m_realized_result_r[i] + self.m_remaining_fraction[i] * result_r
            logger.ShadowOpportunity(self.m_signal_id[i], self.m_block_reason[i], self.m_context_profile[i], self.m_entry_model[i], _Symbol, self.m_direction[i], self.m_entry_time[i], TimeCurrent(), self.m_entry_price[i], exit_price, self.m_sl[i], self.m_tp[i], self.m_risk_reward_ratio[i], self.m_risk_multiplier[i], self.m_trade_management_mode[i], result_r, exit_reason, bars_held, self.m_mfe_r[i], self.m_mae_r[i], self.m_trigger_hour[i], self.m_setup_quality_score[i], self.m_scalping_score[i], self.m_directional_di_separation[i], self.m_trade_directional_momentum_atr[i], self.m_adx[i], self.m_tick_volume_ratio[i], self.m_range_compression_ratio[i], self.m_bollinger_width_atr[i], self.m_ema_alignment_score[i], self.m_market_structure_score[i], self.m_breakout_distance_atr[i], self.m_expansion_atr[i])
            self.ResetSlot(i)

