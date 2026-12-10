"""The binding rules of PRD section 4 and CLAUDE.md, checked on the MQL5 sources themselves, and the defaults of
the EA's inputs against the PRD's presets and risk defaults."""

from __future__ import annotations

import re
from pathlib import Path

from tools.parity.presets import PRESETS
from tools.presets import ENUMS, default_inputs

ROOT = Path(__file__).resolve().parents[1]
MQL = ROOT / "mql5"
SOURCES = sorted(p for p in MQL.rglob("*") if p.suffix in (".mq5", ".mqh") and "cases" not in p.parts)


def code(path: Path) -> str:
    """The file without its comments."""
    text = re.sub(r"/\*.*?\*/", "", path.read_text(), flags=re.S)
    return "\n".join(line.split("//")[0] for line in text.splitlines())


def users_of(pattern: str) -> set[str]:
    return {p.relative_to(MQL).as_posix() for p in SOURCES if re.search(pattern, code(p))}


def test_no_dll_is_imported():
    assert users_of(r"#import") == set()


def test_orders_are_sent_in_one_file_only():
    """Every order carries SL and TP because one file builds every request."""
    assert users_of(r"\bOrderSend(Async)?\s*\(") == {"Include/Neke/Orders.mqh"}
    assert users_of(r"\.(PositionOpen|Buy|Sell|BuyLimit|SellLimit|BuyStop|SellStop|OrderOpen)\s*\(") == set()
    orders = code(MQL / "Include" / "Neke" / "Orders.mqh")
    open_request = orders[orders.index("req.action = TRADE_ACTION_DEAL") : orders.index("bool check_ok")]
    assert "req.sl = sl;" in open_request and "req.tp = tp;" in open_request


def test_the_size_comes_from_the_risk_module_only():
    assert users_of(r"\bNkSizePosition\s*\(") <= {"Include/Neke/Risk.mqh", "Scripts/Neke/tests/TestRisk.mqh"}
    assert users_of(r"\bNkCheckEntry\s*\(") <= {
        "Include/Neke/Risk.mqh",
        "Include/Neke/Entry.mqh",
        "Scripts/Neke/tests/TestRisk.mqh",
    }


def test_every_entry_goes_through_entry_decide():
    """Orders are opened by CNkTrader::Execute only, and Execute is reached only with the result of
    Entry::Decide."""
    assert users_of(r"m_orders\.Open\s*\(") == {"Include/Neke/Trader.mqh"}
    trader = code(MQL / "Include" / "Neke" / "Trader.mqh")
    assert trader.count("m_orders.Open(") == 1
    calls = [m.start() for m in re.finditer(r"(?<!bool              )\bExecute\(e\);", trader)]
    assert len(calls) == 2
    for at in calls:
        before = trader[:at]
        assert before.rindex("Entry::Decide(m_ctx, signal, e);") > before.rindex("void              ")
    assert trader.count("OpenPaper(e);") == 1 and users_of(r"Entry::Decide\s*\(") == {"Include/Neke/Trader.mqh"}


def test_indicators_are_our_own():
    assert users_of(r"\b(iATR|iMA|iRSI|iBands|iCustom|IndicatorCreate)\s*\(") == set()


def test_the_network_is_used_for_the_licence_check_only():
    assert users_of(r"\bWebRequest\s*\(") == {"Include/Neke/Licence.mqh"}
    assert users_of(r"\b(SocketCreate|SocketConnect|SendMail|SendFTP)\s*\(") == set()
    licence = (MQL / "Include" / "Neke" / "Licence.mqh").read_text()
    assert licence.index("#ifdef NEKE_MARKET_BUILD") < licence.index("WebRequest(") < licence.rindex("#endif\n     }")


def test_only_positions_with_the_eas_magic_numbers_are_touched():
    trader = code(MQL / "Include" / "Neke" / "Trader.mqh")
    adopt_loop = trader[
        trader.index("void              Reconcile") : trader.index("//--- trades of ours whose position is gone")
        if "//--- trades of ours" in trader
        else None
    ]
    assert "IsOurMagic(PositionGetInteger(POSITION_MAGIC))" in adopt_loop
    assert users_of(r"\b(PositionClose|PositionClosePartial|PositionModify|OrderDelete)\s*\(") == set()


def test_time_goes_through_the_clock():
    """Engines and risk never read the terminal's clocks themselves."""
    allowed = {
        "Include/Neke/Clock.mqh",
        "Include/Neke/Notify.mqh",
        "Include/Neke/Licence.mqh",
        "Include/Neke/Orders.mqh",
        "Experts/Neke/NeketraderEA.mq5",
        "Scripts/Neke/ExportBars.mq5",
        "Scripts/Neke/ClockCheck.mq5",  # read-only: it prints the terminal's clocks side by side (PRD 16 B56)
    }
    assert users_of(r"\b(TimeCurrent|TimeTradeServer|TimeGMT|TimeLocal)\s*\(") <= allowed
    # the quote clock: when a bar is closed, and the server's offset from a fresh quote (B56); and the script
    assert users_of(r"\bTimeCurrent\s*\(") == {"Include/Neke/Clock.mqh", "Scripts/Neke/ClockCheck.mq5"}


def test_first_attach_starts_in_off():
    ea = code(MQL / "Experts" / "Neke" / "NeketraderEA.mq5")
    assert "g_ctx.mode = NK_MODE_OFF;" in ea[ea.index("if(loaded != NK_STATE_LOADED)") : ea.index("g_licence.Init(")]
    assert "mode = NK_MODE_OFF;" in code(MQL / "Include" / "Neke" / "Context.mqh")


def as_number(value) -> float:
    if isinstance(value, str) and value in ("true", "false"):
        return 1.0 if value == "true" else 0.0
    return float(value)


def test_the_risk_defaults_are_the_prds():
    d = default_inputs()
    assert (
        as_number(d["InpRiskPerTradePct"]),
        as_number(d["InpMaxDailyLossPct"]),
        as_number(d["InpMaxDrawdownPct"]),
    ) == (0.5, 2.0, 10.0)
    assert (
        int(d["InpMaxOpenTradesTotal"]),
        int(d["InpMaxOpenTradesPerSymbol"]),
        int(d["InpMaxTradesPerSymbolPerDay"]),
    ) == (6, 6, 6)  # PRD 16 B40 (4, 1 and 1 before)
    # B40: the open stops together cannot lose more than a day may
    assert as_number(d["InpMaxOpenRiskPct"]) == 2.0 == as_number(d["InpMaxDailyLossPct"])
    assert as_number(d["InpMaxEntryDriftR"]) == 0.3 and as_number(d["InpMinLotMaxRiskPct"]) == 0.0
    assert int(d["InpApprovalTimeoutSeconds"]) == 300 and int(d["InpSpreadBreachSeconds"]) == 120
    assert (int(d["InpNewsMinutesBefore"]), int(d["InpNewsMinutesAfter"])) == (30, 30)
    assert d["InpResumeModeAfterRestart"] == "true" and d["InpMaxSpreadPoints"] == ""  # no default spread cap
    assert d["InpTradingDay"] == ENUMS["NK_DAY_UTC"]


def test_every_engine_ships_switched_off_with_its_optional_exits_off():
    d = default_inputs()
    for prefix in ("E1L", "E1U", "E2", "E3", "E5"):
        assert d[f"{prefix}_Enable"] == "false"
        assert d[f"{prefix}_PairSettings"] == ENUMS["NK_PAIRS_BUILTIN"]
        for name in ("BreakevenAtR", "TrailAtrMult", "TrailAfterR", "PartialTpR", "MinStepR"):
            assert as_number(d[f"{prefix}_{name}"]) == 0.0
        assert int(d[f"{prefix}_StaleAfterBars"]) == 0
    magics = [int(d[f"{p}_Magic"]) for p in ("E1L", "E1U", "E2", "E3", "E5")]
    assert magics == [270101, 270102, 270103, 270104, 270105]


def test_the_engine_inputs_default_to_the_presets_the_parity_tests_run():
    """tools/parity/presets.py (what the Python parity tests use) and EngineInputs.mqh (what the EA and
    Test_Parity.mq5 use) must describe the same three presets."""
    d = default_inputs()
    tz = {None: ENUMS["NK_TZ_UTC"], "Europe/London": ENUMS["NK_TZ_LONDON"]}
    stop = {"range_mid": 0, "range_opposite": 1, "atr": 2}
    tf = {"M5": ENUMS["PERIOD_M5"], "M15": ENUMS["PERIOD_M15"]}
    for prefix, name in (("E1L", "range_breakout_london"), ("E1U", "range_breakout_us")):
        _, timeframe, p = PRESETS[name]
        assert d[f"{prefix}_Timeframe"] == tf[timeframe] and d[f"{prefix}_Tz"] == tz[p["tz"]]
        assert (
            d[f"{prefix}_RangeStart"],
            d[f"{prefix}_RangeEnd"],
            d[f"{prefix}_EntryEnd"],
            d[f"{prefix}_ExitTime"],
        ) == (p["range_start_utc"], p["range_end_utc"], p["entry_end_utc"], p["exit_utc"])
        assert (
            int(d[f"{prefix}_AtrPeriod"]) == p["atr_period"] and as_number(d[f"{prefix}_BufferAtr"]) == p["buffer_atr"]
        )
        assert as_number(d[f"{prefix}_MinRangeAtr"]) == (p["min_range_atr"] or 0.0)
        assert as_number(d[f"{prefix}_MaxRangeAtr"]) == (p["max_range_atr"] or 0.0)
        assert d[f"{prefix}_Stop"] == stop[p["sl"]] and as_number(d[f"{prefix}_SlAtrMult"]) == p["sl_atr_mult"]
        assert as_number(d[f"{prefix}_RR"]) == p["rr"] and d[f"{prefix}_TargetPrevDay"] == "false"
        assert d[f"{prefix}_TrendFilter"] == (1 if p["trend_filter"] == "ema" else 0)
        assert int(d[f"{prefix}_EmaPeriod"]) == p["ema_period"] and d[f"{prefix}_HtfTrend"] == 0
        assert d[f"{prefix}_VolBand"] == "false"
        assert as_number(d[f"{prefix}_MaxSpreadStopFrac"]) == (p["max_spread_stop_frac"] or 0.0)
        assert int(d[f"{prefix}_MaxHoldMinutes"]) == (p["max_hold_minutes"] or 0)
    _, timeframe, p = PRESETS["order_block"]
    assert d["E2_Timeframe"] == tf[timeframe] and int(d["E2_AtrPeriod"]) == p["atr_period"]
    assert as_number(d["E2_DisplacementAtr"]) == p["displacement_atr"] and int(d["E2_SwingLen"]) == p["swing_len"]
    assert d["E2_RequireBos"] == "true" and int(d["E2_MaxZoneAgeBars"]) == p["max_zone_age_bars"]
    assert d["E2_Confirm"] == 0 and d["E2_TrendFilter"] == 0 and d["E2_HtfTrend"] == 0 and d["E2_VolBand"] == "false"
    assert (d["E2_SessionStart"], d["E2_SessionEnd"], d["E2_SessionTz"]) == (
        p["session"]["start_utc"],
        p["session"]["end_utc"],
        0,
    )
    e = p["exit"]
    assert as_number(d["E2_SlBufferAtr"]) == e["sl_buffer_atr"] and as_number(d["E2_MinStopAtr"]) == e["min_stop_atr"]
    assert as_number(d["E2_MaxStopAtr"]) == 0.0 and as_number(d["E2_RR"]) == e["rr"]
    assert int(d["E2_MaxHoldMinutes"]) == e["max_hold_minutes"] and d["E2_ExitBeforeRollover"] == "true"
    assert d["E2_RolloverUtc"] == e["rollover_utc"] and d["E2_TargetStructure"] == "false"


def test_no_text_of_the_product_promises_profit():
    """PRD principle 9. Checked on what the customer reads: the EA's texts, the docs and the website."""
    banned = re.compile(r"guarantee|risk[- ]free|sure profit|can't lose|cannot lose|get rich", re.I)
    readable = [p for p in SOURCES] + sorted((ROOT / "docs").glob("*.md")) + sorted((ROOT / "site").glob("*.html"))
    for path in readable:
        if path.name == "PRD.md":
            continue
        hits = [m.group(0) for m in banned.finditer(path.read_text())]
        assert not hits, f"{path.relative_to(ROOT)}: {hits}"


# ----------------------------------------------------------------------------- findings of the run-time review


def test_one_failed_request_never_holds_back_another():
    """A failed stop move or a failed restore of SL / TP must not delay a time exit: each purpose has its own
    waiting time, the time exit runs first, and a stop that is already crossed closes the position."""
    types = code(MQL / "Include" / "Neke" / "Types.mqh")
    assert all(name in types for name in ("close_at", "modify_at", "protect_at", "gone_since"))
    trader = code(MQL / "Include" / "Neke" / "Trader.mqh")
    assert "retry_at" not in trader and "retry_n" not in trader
    manage = trader[trader.index("void              ManageLive") : trader.index("void              CloseAll")]
    assert manage.index('TryClose(i, "time", now);') < manage.index("Protect(i, now);")
    protect = trader[trader.index("void              Protect") : trader.index("void              OpenPaper")]
    assert 'TryClose(index, "sl", now);' in protect and "bool crossed" in protect


def test_a_trade_is_never_written_off_without_its_deals():
    trader = code(MQL / "Include" / "Neke" / "Trader.mqh")
    close_out = trader[trader.index("bool              CloseOut") : trader.index("void              Reconcile")]
    no_deals = close_out[close_out.index("if(!(out_volume > 0))") : close_out.index("double close_price")]
    assert "return(false);" in no_deals and "RemoveTrade" not in no_deals and "AddClosed" not in no_deals
    assert "HistorySelectByPosition(position_id)" in close_out
    ea = code(MQL / "Experts" / "Neke" / "NeketraderEA.mq5")
    timer = ea[ea.index("void OnTimer()") : ea.index("void OnTick()")]
    assert timer.index("if(!Connected())") < timer.index("g_trader.Reconcile(now);")


def test_the_ea_waits_for_the_trade_server_and_a_reattach_starts_in_off():
    ea = code(MQL / "Experts" / "Neke" / "NeketraderEA.mq5")
    init = ea[ea.index("int OnInit()") : ea.index("void OnDeinit")]
    assert "if(Connected())" in init and "g_waiting = true;" in init and "g_ctx.Reset();" in init
    deinit = ea[ea.index("void OnDeinit") : ea.index("void OnTimer()")]
    assert "reason == REASON_REMOVE" in deinit and "g_ctx.mode = NK_MODE_OFF;" in deinit
    start = ea[ea.index("int Start(void)") : ea.index("bool Connected(void)")]
    assert "NkSetStateAside" in start and "NK_STATE_UNUSABLE" in start


def test_a_bar_is_closed_by_the_quote_clock_and_every_pair_has_a_panel_row():
    bars = code(MQL / "Include" / "Neke" / "Bars.mqh")
    assert "clock.NowServer()" not in bars and bars.count("clock.QuoteServer()") == 2
    types = code(MQL / "Include" / "Neke" / "Types.mqh")
    panel = code(MQL / "Include" / "Neke" / "Panel.mqh")
    # 18 since E6 joined the EA (PRD 16 B35, B36); 24 since E7 and E8 (B55): the owner's 18 and the three index pairs
    assert re.search(r"#define NK_MAX_PAIRS\s+24\b", types)
    assert re.search(r"#define NK_PANEL_PAIRS\s+NK_MAX_PAIRS", panel)
    assert "CButton           m_cell[NK_PANEL_PAIRS];" in panel  # a cell for every pair (PRD 16 B43)
    assert "virtual void      OnClickButtonClose" in panel  # the dialog's X must not remove the EA


def test_a_timeout_after_a_send_is_an_unknown_result_and_is_not_retried():
    orders = code(MQL / "Include" / "Neke" / "Orders.mqh")
    send = orders[orders.index("bool sent = m_trade.OrderSend(req, res);") : orders.index("if(NkRetcodeSuccess(rc))")]
    assert "rc == TRADE_RETCODE_TIMEOUT || rc == TRADE_RETCODE_CONNECTION" in send and "out.unknown = true;" in send


def test_crypto_other_than_btcusd_is_refused_at_start_and_before_every_order():
    """Owner decision 2026-11-18 (PRD section 16 B28): BTCUSD is the one crypto pair the EA trades."""
    symbols = code(MQL / "Include" / "Neke" / "Symbols.mqh")
    refused = symbols[symbols.index("string NkCryptoRefused") :]
    assert 'base == "BTCUSD"' in refused[: refused.index("}")]
    ea = code(MQL / "Experts" / "Neke" / "NeketraderEA.mq5")
    assert "NkCryptoRefused(bases[s])" in ea[ea.index("string BuildPairs(void)") :]
    entry = code(MQL / "Include" / "Neke" / "Entry.mqh")
    decide = entry[entry.index("static void       Decide") :]
    assert decide.index("NkCryptoRefused(signal.base)") < decide.index("NkCheckEntry(")
    risk = code(MQL / "Include" / "Neke" / "Risk.mqh")
    # crypto trades on weekends, as in trading_bot; a US index CFD is not held back by the forex rule (PRD 16 B55)
    assert "!spec.crypto && !spec.index && NkWeekendBlocked" in risk


def test_every_pair_runs_its_own_engine_instance():
    trader = code(MQL / "Include" / "Neke" / "Trader.mqh")
    assert "CNkEngine *engine = m_ctx.pairs[i].impl;" in trader
    assert "m_ctx.engines[m_ctx.pairs[i].engine]" not in trader
    ea = code(MQL / "Experts" / "Neke" / "NeketraderEA.mq5")
    assert "NkMakePairEngine(engines[i].code, bases[s], builtin)" in ea


def test_panel_lines_fit_a_chart_label():
    """MetaTrader draws at most 63 characters of a chart label and drops the rest without a sign (seen on the owner's
    terminal, 2026-11-19). The panel cuts every line to NK_PANEL_CHARS; its fixed messages must fit whole."""
    panel = (MQL / "Include" / "Neke" / "Panel.mqh").read_text()
    view = (MQL / "Include" / "Neke" / "PanelView.mqh").read_text()
    limit = 63
    defines = dict(re.findall(r"#define\s+(NK_PANEL_CHARS\w*)\s+(\d+)", view + panel))
    assert int(defines["NK_PANEL_CHARS"]) == limit
    assert int(defines["NK_PANEL_CHARS_BOX"]) <= limit  # a line of the selected pair's box
    assert int(defines["NK_PANEL_CHARS_TILE"]) <= limit
    messages = re.findall(r'Say\("([^"]*)"\)', panel)
    assert messages, "no fixed panel message found"
    for message in messages:
        assert len(message) <= limit, message
    longest_mode = "Mode: Approve"
    for added in re.findall(r'status \+= "([^"]*)"', panel):
        assert len(longest_mode + added) <= limit, added
    for fixed in re.findall(r'w0 = "([^"]*)" \+ \(StringLen\(w0\)', panel):  # a red line that says it all by itself
        assert len(fixed) <= limit, fixed


def test_no_engine_sees_bars_that_cannot_be_real():
    """PRD 16 B48: on the first bar after the account was changed (2026-12-02) the terminal served bars with a price
    near zero as synchronised, and E1L signalled on three symbols from them. The bars are judged before any engine
    prepares or evaluates them, and a pair with such a bar looks again next second instead of deciding."""
    trader = code(MQL / "Include" / "Neke" / "Trader.mqh")
    start = trader.index("void              RunEngines(const datetime now)")
    run = trader[start : trader.index("void              Remember(")]
    fault = run.index("string fault = NkBarsFault(x, tick);")
    assert run.index("NkLoadClosedBars(symbol, engine.tf") < fault < run.index("engine.Prepare(x);")
    assert run.index("engine.Prepare(x);") < run.index("engine.Evaluate(x, x.n - 1")
    guard = run[fault : run.index("engine.Prepare(x);")]
    assert '"bars not ready in the terminal: " + fault' in guard
    assert "m_ctx.pairs[i].last_bar = before;" in guard and "m_ctx.pairs[i].retry = true;" in guard
    assert "continue;" in guard
    bars = (MQL / "Include" / "Neke" / "Bars.mqh").read_text()
    assert re.search(r"#define NK_BAR_MAX_MOVE\s+0\.20\b", bars)
    assert users_of(r"\bNkBarsFault\(") == {
        "Include/Neke/Bars.mqh",
        "Include/Neke/Trader.mqh",
        "Scripts/Neke/tests/TestIndicators.mqh",
    }


def test_the_panel_says_what_to_do_when_metatrader_lets_no_order_through():
    """PRD 16 B46. MetaTrader unticks an EA's "Allow Algo Trading" box when the account is changed; on 2026-12-02
    the owner's panel answered a click on Auto with a reason cut after "(its ...". The four causes each have a fix
    that fits a chart label, and the panel shows it in every mode, not only after a click."""
    types = (MQL / "Include" / "Neke" / "Types.mqh").read_text()
    view = (MQL / "Include" / "Neke" / "PanelView.mqh").read_text()
    codes = re.findall(r"#define (NK_TRADING_\w+)\s+(\d)", types)
    assert [c for c, _ in codes] == [
        "NK_TRADING_OK",
        "NK_TRADING_TERMINAL",
        "NK_TRADING_EA_BOX",
        "NK_TRADING_ACCOUNT",
        "NK_TRADING_BROKER",
    ] and [int(n) for _, n in codes] == [0, 1, 2, 3, 4]

    def texts(source: str, function: str) -> dict[str, str]:
        body = source[source.index(function) :]
        body = body[: body.index("\n  }\n")]
        found = re.findall(r'case (NK_TRADING_\w+):\s+return\(((?:"(?:[^"\\]|\\.)*"\s*)+)\);', body)
        return {c: "".join(re.findall(r'"((?:[^"\\]|\\.)*)"', t)).replace('\\"', '"') for c, t in found}

    causes, todo, fix = (
        texts(types, "string NkTradingCause"),
        texts(types, "string NkTradingTodo"),
        texts(view, "string NkTradingFix"),
    )
    blocks = [c for c, _ in codes[1:]]
    assert list(causes) == list(todo) == list(fix) == blocks
    for block in blocks:
        assert causes[block] and todo[block] and fix[block]
        assert len("Cannot trade yet: " + fix[block]) <= 63, fix[block]
        assert len("Approve refused: " + fix[block]) <= 63, fix[block]
    assert "F7" in fix["NK_TRADING_EA_BOX"] and '"Allow Algo Trading"' in fix["NK_TRADING_EA_BOX"]
    assert "F7" in todo["NK_TRADING_EA_BOX"] and "account is changed" in todo["NK_TRADING_EA_BOX"]
    # the order the causes are asked in is Entry's, and its words are these
    entry = code(MQL / "Include" / "Neke" / "Entry.mqh")
    block = entry[entry.index("static int        TradingBlock(void)") : entry.index("static string     TradingRefused")]
    asked = re.findall(r"return\((NK_TRADING_\w+)\);", block)
    assert asked == [*blocks, "NK_TRADING_OK"]
    assert "return(NkTradingCause(TradingBlock()));" in entry
    # the panel reads the cause in every mode (before the mode is looked at), never in the tester
    panel = code(MQL / "Include" / "Neke" / "Panel.mqh")
    collect = panel[panel.index("void              Collect(NkPanelView &v)") : panel.index("void              Draw(")]
    assert collect.index("v.blocked = Blocked();") < collect.index("if(m_ctx.mode == NK_MODE_OFF)")
    assert "return(m_ctx.tester ? NK_TRADING_OK : Entry::TradingBlock());" in panel
    assert "w0 = NkBlockedLine(v.blocked) +" in collect and "NkWarnLines(w0, w1, v.warn0, v.warn1)" in collect
    assert "Say(NkBlockedAnswer(NkModeName(mode), block));" in panel
    # the log's what-to-do is the one for the cause
    trader = code(MQL / "Include" / "Neke" / "Trader.mqh")
    assert "todo = NkTradingTodo(block);" in trader


def test_the_panel_reads_a_pairs_state_from_words_the_ea_really_writes():
    """PRD 16 B43: a cell's state (idle, blocked, waiting) is told from the first words of the pair's last reason.
    Those words must be the ones the engines and Trader.mqh write, and the state is for display only."""
    view = code(MQL / "Include" / "Neke" / "PanelView.mqh")
    cell = view[view.index("int NkPairCell") : view.index("string NkCellText")]
    prefixes = re.findall(r'StringFind\(c\.reason, "([^"]+)"\) == 0', cell)
    assert prefixes == ["signal blocked", "order failed", "outside "]
    trader = (MQL / "Include" / "Neke" / "Trader.mqh").read_text()
    assert 'last_reason = "signal blocked: "' in trader and 'last_reason = "order failed: "' in trader
    hours = [
        text
        for p in SOURCES
        if p.name not in ("PanelView.mqh", "TestPanel.mqh")
        for text in re.findall(r'NkDecisionNone\(d, (?:[^"]*\? )?"(outside [^"]*)"', p.read_text())
    ]
    assert len(hours) >= 4, hours  # the breakout's window, the zones' and the profile's session, the overlap
    # display only: nothing but the panel and its tests reads the state of a cell
    assert users_of(r"\bNkPairCell\(") == {
        "Include/Neke/PanelView.mqh",
        "Include/Neke/Panel.mqh",
        "Scripts/Neke/tests/TestPanel.mqh",
    }
    # the switch acts on the pair the box shows and pins the box to it first: a box that moved on to another pair
    # after each click switched off six pairs on the owner's account (2026-11-30)
    src = code(MQL / "Include" / "Neke" / "Panel.mqh")
    switch = src[src.index("if(lparam == m_switch.Id())") :]
    assert switch.index("m_selected = m_shown;") < switch.index("ClickPair(m_shown);") < switch.index("return(true);")
    assert src.count("ClickPair(") == 2  # its definition and this one call
    assert '"Switch off" : "Switch on"' in src  # the button names what a click does
    # the panel still draws through the standard dialog; a script (the preview) is the one exception
    panel = (MQL / "Include" / "Neke" / "Panel.mqh").read_text()
    assert "#define NK_PANEL_BASE CAppDialog" in panel and "class CNkPanel : public NK_PANEL_BASE" in panel
    assert users_of(r"#define NK_PANEL_PREVIEW") == {"Scripts/Neke/PanelPreview.mq5"}


def test_a_licence_watch_keeps_the_customers_choice_and_gives_it_back():
    """PRD 16 B38: a failed licence check used to overwrite the chosen mode, so Auto never returned. The switch
    to Watch for the licence and the way back keep `chosen_mode`; a loss limit and a refused account check do
    not use that path (EA-FR-8: only the customer switches those back)."""
    trader = code(MQL / "Include" / "Neke" / "Trader.mqh")
    set_mode = trader[trader.index("void              SetMode") : trader.index("string            WhyNoTrades")]
    assert "if(!keep_choice)\n         m_ctx.chosen_mode = mode;" in set_mode
    ea = code(MQL / "Experts" / "Neke" / "NeketraderEA.mq5")
    kept = re.findall(r"SetMode\(([^;]*), false, true\);", ea)
    assert len(kept) == 2 and all("licence" in call for call in kept)
    # inside the trader (loss limits, a refused order, an unprotected position) no switch keeps the choice
    assert not re.findall(r"SetMode\([^;]*, (?:true|false), true\);", trader)
    restore = ea[ea.index("void RestoreChosenMode") : ea.index("void LogWhyNoTrades")]
    assert "NkLicenceMode(g_ctx.mode, g_ctx.chosen_mode, true)" in restore and "ModeRefused(back)" in restore
    licence = code(MQL / "Include" / "Neke" / "Licence.mqh")
    assert "ENUM_NK_MODE NkLicenceMode(" in licence


def test_a_symbol_map_that_names_a_missing_symbol_does_not_refuse_the_start():
    """PRD 16 B38, EA-FR-50: the search for the base name runs also when the mapped name does not exist."""
    symbols = code(MQL / "Include" / "Neke" / "Symbols.mqh")
    resolve = symbols[symbols.index("string NkResolveSymbol") : symbols.index("bool NkReadSpec")]
    assert "if(StringLen(mapped) > 0 && SymbolInfoInteger(mapped, SYMBOL_EXIST))\n      return(mapped);" in resolve
    assert 'mapped : ""' not in resolve and "SymbolsTotal(false)" in resolve


def test_several_positions_a_symbol_come_with_their_two_guards_and_the_group_exits():
    """PRD 16 B39 and B40, the owner's decisions of 2026-11-23: group exits on by default; up to 6 positions a
    symbol, never added to a group in loss, the open risk capped. The reference's own defaults (one position a
    symbol, no group) stay in NkRiskDefaults and the mirror, so the recorded risk cases mean what they did."""
    d = default_inputs()
    assert d["InpGroupExits"] == "true"
    names = ("InpGroupTakeProfitR", "InpGroupStopLossR", "InpGroupLockAtR", "InpGroupLockR")
    tp, sl, at, keep = (as_number(d[k]) for k in names)
    assert 0 <= sl < 1.0 and (at == 0 or keep < at) and (tp == 0 or at == 0 or at < tp)
    ea = code(MQL / "Experts" / "Neke" / "NeketraderEA.mq5")
    assert "g_ctx.risk.no_add_to_losing_group = true;" in ea and "InpNoAdd" not in ea  # a rule, not an input
    assert "g_trader.ManageGroups(now);" in ea
    risk = code(MQL / "Include" / "Neke" / "Risk.mqh")
    defaults = risk[risk.index("void NkRiskDefaults") : risk.index("bool NkParseDrawdownSteps")]
    assert "c.max_open_per_symbol = 1;" in defaults and "c.no_add_to_losing_group = false;" in defaults
    assert "c.group_exits = false;" in defaults
    check = risk[risk.index("void NkCheckEntry") :]
    order = ("s.open_on_symbol >= c.max_open_per_symbol", "c.no_add_to_losing_group", "s.trades_today >= c.max_trades")
    assert [check.index(x) for x in order] == sorted(check.index(x) for x in order)
    # a group exit closes through the one close path and the lock through the one modify path; a stop is only
    # ever improved, and every position keeps its own SL and TP
    trader = code(MQL / "Include" / "Neke" / "Trader.mqh")
    groups = trader[trader.index("void              ManageGroups") : trader.index("void              CloseAll")]
    assert "TryClose(members[m], exit, now);" in groups and "m_orders.Modify(" in groups
    assert groups.count("NkStopImproves(") == 2 and "held_tp" in groups and "OrderSend" not in groups
    assert "m_ctx.trades[k].engine < 0" in groups  # an orphan trade is left out (B24)


def test_every_reader_of_the_loss_limits_knows_whether_a_real_trade_is_open():
    """PRD 16 B50: the drawdown limit is used up only while no real EA trade is open, so whoever asks the limits
    must say how many are. One count, taken with the result itself; every caller of the rule passes it on."""
    ctx = code(MQL / "Include" / "Neke" / "Context.mqh")
    refresh = ctx[ctx.index("void              RefreshResult") : ctx.index("int               OwnDailyCount")]
    assert "int n = OpenResults(net, base_equity);" in refresh and "open_real = n;" in refresh
    state_for = ctx[ctx.index("void              AccountStateFor") :]
    assert "s.open_real = open_real;" in state_for[: state_for.index("for(int i = 0")]
    assert users_of(r"\bNkAccountBreach\s*\(") == {
        "Include/Neke/Risk.mqh",
        "Include/Neke/Trader.mqh",
        "Scripts/Neke/tests/TestRisk.mqh",
    }
    trader = code(MQL / "Include" / "Neke" / "Trader.mqh")
    asked = [m.start() for m in re.finditer(r"NkAccountBreach\(s, m_ctx\.risk\)", trader)]
    assert len(asked) == 2  # a switch of mode, and the timer's check
    for at in asked:
        assert "s.open_real = m_ctx.open_real;" in trader[at - 200 : at]
    risk = code(MQL / "Include" / "Neke" / "Risk.mqh")
    used_up = risk[risk.index("string NkDrawdownUsedUp") : risk.index("string NkAccountBreach")]
    assert "!c.entry_within_loss_limits" in used_up and "s.open_real > 0" in used_up  # off by default; never mid-trade
    assert users_of(r"\bNkDrawdownUsedUp\s*\(") == {"Include/Neke/Risk.mqh"}  # one rule, asked through the limits


def test_a_symbols_own_risk_is_read_in_the_risk_module_only_and_is_off_by_default():
    """PRD 16 B51: `RiskPerTradeBySymbol` puts a symbol's own number in the place of RiskPerTradePct. It is read in
    Risk.mqh and nowhere else (principle 2), there is no fixed-lot input, and the list is empty unless typed."""
    d = default_inputs()
    assert d["InpRiskPerTradeBySymbol"] == ""
    assert not [k for k in d if re.search(r"lot", k, re.I) and k != "InpMinLotMaxRiskPct"]  # no fixed-lot input
    risk = code(MQL / "Include" / "Neke" / "Risk.mqh")
    defaults = risk[risk.index("void NkRiskDefaults") : risk.index("bool NkParseDrawdownSteps")]
    assert "c.risk_symbols = 0;" in defaults  # the reference's behaviour, so its recorded cases mean what they did
    # the two readers of the risk %: the size of a trade, and B50's "one trade's own risk"
    check = risk[risk.index("void NkCheckEntry") :]
    assert "NkEffectiveRiskPct(NkBaseRiskPct(c, signal.base), s.drawdown_pct, signal.atr_ratio, c)" in check
    used_up = risk[risk.index("string NkDrawdownUsedUp") : risk.index("string NkAccountBreach")]
    assert "NkEffectiveRiskPct(NkSmallestRiskPct(c), s.drawdown_pct, 0.0, c)" in used_up
    helpers = risk[risk.index("double NkBaseRiskPct") : risk.index("struct NkBotResult")]
    assert risk.count("c.risk_per_trade_pct") == helpers.count("c.risk_per_trade_pct") + 1  # + the default itself
    tests = "Scripts/Neke/tests/TestRisk.mqh"
    assert users_of(r"\bNkBaseRiskPct\s*\(") == {"Include/Neke/Risk.mqh", tests}
    assert users_of(r"\bNkSmallestRiskPct\s*\(") == {"Include/Neke/Risk.mqh", tests}
    for name in ("Entry.mqh", "Trader.mqh", "Context.mqh", "Orders.mqh"):  # nothing else names the risk %
        assert "risk_per_trade_pct" not in code(MQL / "Include" / "Neke" / name), name
        assert "risk_symbol" not in code(MQL / "Include" / "Neke" / name), name
    # the text is read strictly at start, held against the limits, and a name must be a traded symbol
    ea = code(MQL / "Experts" / "Neke" / "NeketraderEA.mq5")
    read = ea[ea.index("string ReadRiskInputs") : ea.index("string BuildPairs")]
    assert (
        "NkParseRiskBySymbol(InpRiskPerTradeBySymbol, g_ctx.risk)" in read
        and "NkRiskBySymbolProblem(g_ctx.risk)" in read
    )
    assert read.index("g_ctx.risk.max_open_risk_pct = InpMaxOpenRiskPct;") < read.index("NkRiskBySymbolProblem(")
    start = ea[ea.index("int Start(void)") :]
    assert (
        start.index("problem = BuildPairs();")
        < start.index("problem = RiskTradedSymbols();")
        < start.index("TakeLock(")
    )
    # ... and the settings are told which symbols are traded, so that B50 asks about those and no others
    assert "NkRiskTradedSymbols(g_ctx.risk, bases, g_ctx.pair_count);" in ea
    users = {"Include/Neke/Risk.mqh", tests, "Experts/Neke/NeketraderEA.mq5"}
    assert users_of(r"\bNkRiskTradedSymbols\s*\(") == users
    assert "c.least_risk_pct = 0.0;" in defaults  # not told: RiskPerTradePct, the rule of 0.12.1
    assert "NkMappedNumber(InpRiskPerTradeBySymbol" not in ea  # the lenient reader of MaxSpreadPoints is not used
