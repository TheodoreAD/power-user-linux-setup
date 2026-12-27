"""How recorded rows become energy, money and agent hours, and what the recorder is told to keep."""

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import cast

import pytest

from tasks import usage, util

_NOON = int(datetime(2026, 12, 20, 12, tzinfo=UTC).timestamp())
_WATT_HOUR = 1e12
_CONF = Path(__file__).parents[2] / "config" / "telegraf" / "windows.conf"


def _conf() -> dict[str, dict[str, list[dict[str, object]]]]:
    return cast(dict[str, dict[str, list[dict[str, object]]]], util.load_toml(_CONF))


def _row(name: str, at: int, fields: dict[str, float], **tags: str) -> usage.Row:
    return {"name": name, "timestamp": _NOON + at, "tags": {"host": "MY-PC", **tags}, "fields": fields}


def _energy(at: int, watt_hours: float) -> usage.Row:
    return _row("energy", at, {"Energy_Raw": watt_hours * _WATT_HOUR}, instance="RAPL_Package0_PKG")


def _session(at: int, cost: float, *, lasted: int, session: str = "s", **more: float) -> usage.Row:
    return _row("claude_session", at, {"cost_usd": cost, "duration_ms": lasted * 1000, **more}, session_id=session)


def _only_day(*rows: usage.Row) -> usage.Usage:
    [found] = usage.tally(rows).days.values()
    return found


def test_a_gap_in_the_recording_loses_no_energy():
    assert _only_day(_energy(0, 100), _energy(60, 101), _energy(7200, 160)).processor_wh == pytest.approx(60)


def test_a_restart_of_windows_starts_the_counter_again():
    assert _only_day(_energy(0, 100), _energy(60, 101), _energy(600, 3)).processor_wh == pytest.approx(4)


def test_rows_out_of_order_give_the_same_energy():
    assert _only_day(_energy(60, 101), _energy(0, 100)).processor_wh == pytest.approx(1)


def test_the_graphics_cards_watts_stand_for_two_minutes_at_most():
    rows = [_row("nvidia_smi", at, {"power_draw_mean": 60}, index="0") for at in (0, 60, 7200)]
    assert _only_day(*rows).graphics_wh == pytest.approx(60 * (60 + 120) / 3600)


def test_what_a_session_spent_before_the_recording_is_not_counted():
    assert _only_day(_session(0, 5, lasted=9000), _session(60, 5.5, lasted=9060)).spend_usd == pytest.approx(0.5)


def test_a_session_begun_during_the_recording_counts_from_nothing():
    rows = [_session(0, 9, lasted=50, session="ended"), _session(300, 0.7, lasted=100)]
    assert _only_day(*rows).spend_usd == pytest.approx(0.7)


def test_an_ended_session_written_again_is_not_new_where_the_rows_begin_later():
    rows = [_session(0, 1, lasted=50), _session(3600, 9, lasted=50, session="ended")]
    [day] = usage.tally(rows, whole=False).days.values()
    assert day.spend_usd == 0


def test_agent_hours_count_only_the_time_in_which_spend_grew():
    rows = [_session(0, 1, lasted=0), _session(60, 2, lasted=60), _session(3600, 2, lasted=3600)]
    assert _only_day(*rows).agent_hours == pytest.approx(5 / 60)


def test_a_share_of_a_window_that_is_over_is_ignored():
    old = _session(0, 1, lasted=0, five_hour_pct=96, five_hour_resets=_NOON - 1, week_pct=99)
    new = _session(60, 1, lasted=60, five_hour_pct=12, five_hour_resets=_NOON + 9000, week_pct=40)
    day = _only_day(old, new)
    assert (day.five_hour_peak, day.week_peak) == (12, 40)


def test_the_growth_of_a_window_counts_once_however_many_sessions_report_it():
    window = {"five_hour_resets": _NOON + 9000, "week_resets": _NOON + 90000}
    shares = [(0, 10, 40), (60, 14, 41), (70, 12, 41), (120, 15, 41)]
    rows = [_session(at, 1, lasted=0, five_hour_pct=five, week_pct=week, **window) for at, five, week in shares]
    day = _only_day(*rows)
    assert (day.five_hour_grown, day.week_grown) == (5, 1)


def test_a_window_that_opened_during_the_recording_grew_from_nothing():
    resets = _NOON + 600 + 5 * 3600
    rows = [_energy(0, 1), _session(1200, 1, lasted=0, five_hour_pct=7, five_hour_resets=resets)]
    assert _only_day(*rows).five_hour_grown == 7


def test_a_session_is_listed_with_its_model_and_who_started_it():
    record = _row("agent_session", 0, {}, session_id="s")
    said = {"name": "docs", "kind": "write", "starter": "main"}
    record["fields"] = cast(dict[str, float], cast(object, said))
    rows = [record, _session(0, 1, lasted=0), _session(60, 3, lasted=60)]
    rows[1]["tags"]["model"] = rows[2]["tags"]["model"] = "m1"
    [agent] = usage.tally(rows).agents.values()
    assert (agent.name, agent.model, agent.starter, agent.spend_usd) == ("docs", "m1", "main", 2)
    assert "| docs  | m1" in usage.render_agents([agent])


def test_tokens_come_from_claude_codes_own_rows_and_not_their_start_time():
    fields = {"gauge": 10, "start_time_unix_nano": 1.7e18}
    assert _only_day(_row("claude_code.token.usage", 0, fields, type="input")).tokens == {"input": 10}


def test_the_cost_adds_the_estimate_and_the_supplys_loss_to_what_was_measured():
    measured = usage.Usage(minutes=60, processor_wh=80, graphics_wh=20)
    own: usage.HostPrices = {"other_watts": 80, "supply_efficiency": 0.9}
    cost = usage.cost_of(measured, {"price_per_kwh": 0.5, "hosts": {"MY-PC": own}}, "MY-PC")
    assert (cost.kwh, cost.total, cost.estimated) == (pytest.approx(0.2), pytest.approx(0.1), True)


def test_without_a_price_the_report_still_gives_the_energy_and_says_what_is_missing():
    day = datetime.fromtimestamp(_NOON, UTC).date()
    text = usage.render("MY-PC", {day: usage.Usage(minutes=60, processor_wh=1500)}, {})
    assert "1.50" in text
    assert "set price_per_kwh" in text
    assert "less than the wall gives" in text


def test_a_cloud_machine_is_priced_for_the_agent_hours_and_for_all_hours():
    day = datetime.fromtimestamp(_NOON, UTC).date()
    found = {day: usage.Usage(minutes=600, agent_slots=set(range(24)))}
    assert "vm: 1.00 for the agent hours, 5.00 for all hours on" in usage.render("MY-PC", found, {"cloud": {"vm": 0.5}})


def test_a_half_written_line_is_skipped(tmp_path: Path):
    path = tmp_path / "metrics.jsonl"
    _ = path.write_text(json.dumps(_energy(0, 1)) + '\n{"name": "ene', encoding="utf-8")
    assert len(list(usage.rows_in([path]))) == 1
    assert len(usage.last_rows(path)) == 1


def test_files_set_aside_before_the_first_day_are_not_read(tmp_path: Path):
    names = ("metrics.jsonl", f"metrics.2026-12-19-{_NOON - 9}.jsonl", f"metrics.2026-12-21-{_NOON + 9}.jsonl")
    for name in names:
        (tmp_path / name).touch()
    found = usage.files_since(tmp_path, datetime.fromtimestamp(_NOON, UTC))
    assert {path.name for path in found} == {names[0], names[2]}


def test_the_recorder_writes_files_only_and_listens_to_this_pc_only():
    conf = _conf()
    assert list(conf["outputs"]) == ["file"]
    assert conf["outputs"]["file"][0]["rotation_max_archives"] == -1
    [receiver] = conf["inputs"]["opentelemetry"]
    assert str(receiver["service_address"]).startswith("http://127.0.0.1:")
    assert receiver["taginclude"] == ["type", "model", "effort", "query_source", "agent.name", "session.id", "host"]


def _taken(source: dict[str, object]) -> set[str]:
    [parsed] = cast(list[dict[str, list[dict[str, str]]]], source["json_v2"])
    return {entry["path"] for entry in [*parsed["tag"], *parsed["field"]]}


def test_no_folder_or_session_name_is_taken_from_the_status_files():
    status, records = (_taken(source) for source in _conf()["inputs"]["file"])
    numbers = {"cost", "context_window", "rate_limits"}
    assert {path.partition(".")[0] for path in status} == {"session_id", "model", *numbers}
    assert records.isdisjoint({"task", "brief", "folder", "worktree", "branch", "why"})
