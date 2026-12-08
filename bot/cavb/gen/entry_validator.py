"""Traducido automaticamente desde EntryValidator.mqh (CAVB v3). No editar a mano."""
import copy  # noqa: F401

from ..mql import *  # noqa: F401,F403
from ..types import *  # noqa: F401,F403
from ..config import C  # noqa: F401


class CAVBEntryValidator:
    def __init__(self):
        pass

    def MinutesInsideWindow(self, now_minutes, start_minutes, end_minutes):
        if start_minutes <= end_minutes:
            return now_minutes >= start_minutes and now_minutes <= end_minutes
        return now_minutes >= start_minutes or now_minutes <= end_minutes

    def DateListed(self, list_, when):
        if StringLen(list_) <= 0:
            return False
        value = MqlDateTime()
        value = TimeToStruct(when)
        date_dash = StringFormat("%04d-%02d-%02d", value.year, value.mon, value.day)
        date_dot = StringFormat("%04d.%02d.%02d", value.year, value.mon, value.day)
        normalized = "," + list_ + ","
        normalized = normalized.replace(" ", "")
        return StringFind(normalized, "," + date_dash + ",") >= 0 or StringFind(normalized, "," + date_dot + ",") >= 0

    def SpreadPass(self, snapshot, reason):
        reason.v = int(BLOCK_NONE)
        point = SymbolInfoDouble(_Symbol, SYMBOL_POINT)
        if not snapshot.valid or point <= 0.0 or snapshot.atr_trigger <= 0.0:
            reason.v = int(BLOCK_DATA_INVALID)
            return False
        spread_points = snapshot.spread / point
        if C.Max_Spread_Points > 0 and spread_points > C.Max_Spread_Points:
            reason.v = int(BLOCK_SPREAD)
            return False
        if C.Max_Spread_ATR_Ratio > 0.0 and snapshot.spread / snapshot.atr_trigger > C.Max_Spread_ATR_Ratio:
            reason.v = int(BLOCK_SPREAD)
            return False
        return True

    def SessionPass(self, signal_time, reason):
        reason.v = int(BLOCK_NONE)
        if not C.Use_Session_Filter:
            return True
        current = MqlDateTime()
        current = TimeToStruct(signal_time)
        now_minutes = int(current.hour * 60 + current.min)
        start_minutes = C.Session_Start_Hour * 60 + C.Session_Start_Minute
        end_minutes = C.Session_End_Hour * 60 + C.Session_End_Minute
        inside = self.MinutesInsideWindow(now_minutes, start_minutes, end_minutes)
        if C.Use_Second_Session_Filter:
            start2_minutes = C.Session2_Start_Hour * 60 + C.Session2_Start_Minute
            end2_minutes = C.Session2_End_Hour * 60 + C.Session2_End_Minute
            inside = inside or self.MinutesInsideWindow(now_minutes, start2_minutes, end2_minutes)
        if not inside:
            reason.v = int(BLOCK_SESSION)
            return False
        return True

    def NewsPass(self, signal_time, reason):
        reason.v = int(BLOCK_NONE)
        if not C.Use_News_Filter:
            return True
        if self.DateListed(C.News_Block_Dates, signal_time):
            reason.v = int(BLOCK_NEWS)
            return False
        return True

