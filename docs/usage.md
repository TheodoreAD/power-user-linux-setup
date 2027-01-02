# Power, load and agent usage

What a machine draws, how busy it is and what the agents on it use, recorded once a minute and kept,
so that it can be priced and compared later. On native Windows so far, without admin:

```shell
inv usage.record    # start, now and after every sign-in; installs Telegraf
inv usage.report    # the last 7 days, or --days 30
inv usage.status    # is it recording?
inv usage.stop      # stop; the recorded files stay
```

[Telegraf](https://github.com/influxdata/telegraf) does the recording. It writes JSON lines to
`~/.local/share/machine-usage/metrics.jsonl` and sets a full file aside under a dated name. Nothing
is deleted and nothing leaves the PC.

## What is measured

- **Processor** — watt-hours from Intel's own energy counter (RAPL), which Windows publishes. It
  counts from the start of Windows, so a gap in the recording loses no energy.
- **NVIDIA graphics card** — watts, read four times a minute; the minute's mean and highest are
  kept.
- **Load** — processor use, memory in use, time since the start.
- **Agents** — for each Claude Code session its model, its spend at API prices, how full its context
  is, and the shares of the 5-hour and weekly limits with their reset times. They come from the
  files the status line keeps in `~/.cache/claude-status/`; folder names in them are not recorded.
- **Who started them** — name, kind, model, effort and starter of each session that the
  `parallel-agents-taudelta` skill started, from its own records. `inv usage.report --agents` lists
  them with what each spent. A subagent's spend is part of its session's.

**The limits belong to the account**, so what is used on another machine or in the app shows in them
too, and in no session here.

**Not measured:** the board, memory, disks, fans, screens, and what the power supply loses. No
counter in a desktop PC sees them. Only a meter at the wall does, and until there is one the
report's kWh is less than the truth, unless you give an estimate.

## Prices

`~/.config/machine-usage/config.toml`, every line optional:

```toml
currency = "EUR"
price_per_kwh = 0.25

[hosts.MY-PC]
other_watts = 45 # your estimate of what is not measured
supply_efficiency = 0.9 # the share of the wall's power that reaches the parts
price_per_month = 40 # what the PC cost, over the months you keep it

[cloud] # what to compare with: a price for an hour, in the same currency
"8 vCPU, 32 GB" = 0.40
```

The report then gives each cloud machine's price twice: for the hours in which agents worked, which
is what a machine started on demand would cost, and for all hours the PC was on. **Agent hours** are
5-minute stretches in which some session's spend grew. **API price** is what the same agent work
would have cost without a subscription, as Claude Code estimates it.

## Tokens, through OpenTelemetry

The recorder also takes OpenTelemetry on `127.0.0.1:4318`. Claude Code sends its own numbers there,
with tokens by kind and model, once `env` in `~/.claude/settings.json` has:

```json
{
  "CLAUDE_CODE_ENABLE_TELEMETRY": "1",
  "OTEL_METRICS_EXPORTER": "otlp",
  "OTEL_EXPORTER_OTLP_PROTOCOL": "http/protobuf",
  "OTEL_EXPORTER_OTLP_ENDPOINT": "http://127.0.0.1:4318"
}
```

It adds your e-mail address and account to every number, and the recorder drops them. Prompts are
not part of the metrics. Leave `OTEL_LOGS_EXPORTER` unset: that is the part that can carry text.

## A hosted dashboard

Any other Telegraf output goes in a file of your own, `~/.config/telegraf/telegraf.d/<name>.conf`,
then run `inv usage.record` again. The files here stay the record: free hosted plans forget after
days or weeks. Such an output sends the PC's name, session ids and model names with the numbers, and
the names of sessions too unless it has `namedrop = ["agent_session"]`.

## LibreHardwareMonitor and its logs

For native Windows.
[LibreHardwareMonitor](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor) is off until
`overrides.toml` has `[packages.librehardwaremonitor]` with `enabled = true`. Then
`spowse windows.configure-hardware-monitor`, in an administrator terminal when something has to
change, sets it up without its menus:

- every sensor logged every 5 s, into one file a day;
- in the tray: processor temperature, power and load, and the graphics card's. A PC with no log yet
  gets them on the second run;
- started at sign-in;
- its web server on port 8085 for this computer only. The program can't listen on one address, so a
  firewall rule blocks the port from outside, and other machines can no longer read the sensors.

It also does what `windows.schedule-hardware-logs` does, below.

- `inv windows.collect-hardware-logs` moves each finished day into
  `~/.local/share/hardware-logs/<computer>/` as `.csv.gz`, with that day's highest temperatures,
  voltages and powers beside it in `.max.csv`. Today's log is left alone, and nothing kept is ever
  removed. Nothing backs the folder up.
- `spowse windows.schedule-hardware-logs` runs that every day at 12:00, or as soon as the PC is on
  after it, without a window and without admin. It replaces the scheduled task `hardware-logs` if
  there is one.

## Updating

Scoop refuses to update a program that runs: `inv usage.stop`, `scoop update telegraf`,
`inv usage.record`.
