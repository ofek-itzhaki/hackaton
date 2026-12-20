# Measurements

Read [the shared rules](../../../../AGENTS.md) first.

`recorded.py` replays the runs in `app/data`. `live.py` reads the telemetry service. `service.py` chooses between them.

**Structure**
- One file per source. `servers.py` and `cisco.py` exist, `netapp.py` and `checkpoint.py` do not yet. Add a new one to `CONNECTORS` in `live.py`. Each has a `Connector` and returns a `Reading`, both defined in `contracts/integrations.py`.
- A connector calls `telemetry.call(...)` with `at_s` and translates field names. It does not decide what is wrong.
- `live.py` opens one session, runs the connectors for the same moments and merges them into a `Snapshot`. One failed connector adds its components to `missing` and does not stop the others.
- If the telemetry run is reset while you read, the session raises. Do not merge two runs.

**Finding the moment**
- `find_marks` finds the fault in the last samples. It does not look at the time of the alert yet.
- The alert arrives after the fault. Convert its time using `observed_at` and `t_s` of a live reading, then look back for the first abnormal sample.
- Fill `marks` with the times you found, and leave out those you did not observe.
- History is kept for about 21 minutes at normal speed, and a restart of the source deletes it.

**Reading the values**
- `quality` of `stale` or `unknown`, and anything in `missing`, is not a measurement.
- A CRC counter can reset. Use `new_errors` in `core/samples.py`, which returns `None` then, and not your own subtraction.
- A standby gateway is healthy. A gateway that is down is not.
- `volume_ms` is the time inside the storage. `write_ms` is what the server waited. Keep them apart.

`make telemetry-record` refreshes the test recording. Add the calls you need to `CALLS` in `scripts/telemetry.py`.
