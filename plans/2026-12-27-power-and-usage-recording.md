---
status: in-progress
updated: 2026-12-27
---

# Power and usage recording

## Context

The user, 2026-12-27: "we need soemthing to measure power consumptionh for each machine, as much as
we can, as time series data, so we can see how much this setup is costing us", "make sure you save
this usage data so we can compare later", "we might want to use otel at some point", and "this is so
we can compare it to cloud".

Built on native Windows: `tasks/usage.py`, `config/telegraf/windows.conf`, `docs/usage.md`. Telegraf
records into plain files, once a minute. The page says what is measured and what is not.

## Decisions

- [DECISION: plain JSON lines on each machine are the store, not a database and not a hosted
  service. The free hosted plans read keep metrics 14 days (Grafana Cloud) or "at least eight days"
  (New Relic), too short to compare months.]
- [DECISION: Telegraf carries it. It reads the counters, receives OpenTelemetry and can forward it,
  on Windows and Linux, so nothing of ours collects.]
- [DECISION: agent spend and limits come from the status line's files. Claude Code's OpenTelemetry
  adds tokens, and no metric for the limits was found in its documentation.]
- [PITFALL: ending the scheduled task ends only the `conhost` around Telegraf. `inv usage.stop` ends
  Telegraf too.]

## State, 2026-12-27

Recording on the first Windows PC: power, load, both limits with their reset times, and each session
with its model, kind, starter, spend and context share. The head office's samples from before it
started are in the store as `metrics.head-office-interim.jsonl`, rows named `head_office_sample`.

## Next

- [ ] After the week's reset on 2026-12-28 06:00: points of each limit per dollar and per agent
      hour, by model, from `inv usage.report --agents` and the rows, against what the head office
      did. The report gives the growth of the limits and each session's spend, and does not divide
      one by the other yet.
- [ ] Subagents: their spend is inside their session's. Alone, with their type, they come only with
      the tokens below.
- [ ] Saves before a compaction have no number anywhere that was read. A compaction shows as a drop
      of `context_pct`.
- [ ] Tokens: the four `env` lines in `docs/usage.md`, "Tokens, through OpenTelemetry", go into the
      user's Claude Code settings. The receiver was tried with made-up numbers only, not with Claude
      Code itself.
- [ ] Linux: `config/telegraf/linux.conf` and a user unit for systemd. Two steps need root:
      Telegraf's package, and reading `/sys/devices/virtual/powercap/intel-rapl/*/energy_uj`, which
      a tmpfiles rule can open to one group at each start. `inputs.file` can then read that counter
      in place of the `intel_powerstat` plugin, which asks for more rights. Everything else in the
      Windows file but `win_perf_counters` works there as it is.
- [ ] Any other Windows PC: `inv usage.record` there. Each machine's files go into a folder of its
      own under `~/.local/share/machine-usage/` on the one that reports; `inv usage.report` reads
      subfolders and keeps the machines apart by name. How they get there is not chosen.
- [ ] After a restart of Windows, check with `inv usage.status` that it records again.

## Open questions

- [NEEDS CLARIFICATION: what a kWh costs, and in which currency? Without it the report gives energy
  only.]
- [NEEDS CLARIFICATION: a meter at the wall for each machine? It costs money, and only it measures
  the whole machine. It has to answer on the local network without its maker's cloud. Until then the
  report takes an estimate.]
- [NEEDS CLARIFICATION: a free Grafana Cloud account, for graphs of the last 14 days? The user would
  open it; the PC's name, session ids and model names would leave the machine.]

## Later

- [DEFERRED: a local dashboard, once somebody wants graphs: the files can be loaded into
  VictoriaMetrics or read by Grafana.]
- [DEFERRED: compressing files older than a month. A busy day is estimated at a few MB; measure it
  after a week.]
- [DEFERRED: how much of the processor's energy the agents' own processes took.]
