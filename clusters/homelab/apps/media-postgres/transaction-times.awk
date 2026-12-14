# PostgreSQL 14 pgbench --log -R, in microseconds. Both clocks start
# at the scheduled time. Subtract each row's lag before taking maxima.
function record(metric, us) {
    total[metric] += us
    if (us > peak[metric]) peak[metric] = us
}

function report(metric) {
    printf "%s_average_ms=%.3f\n", metric, total[metric] / NR / 1000
    printf "%s_max_ms=%.3f\n", metric, peak[metric] / 1000
}

NF != 7 || $3 !~ /^[0-9]+$/ || $7 !~ /^[0-9]+$/ || $7 > $3 {
    invalid = 1
    exit 1
}

{
    record("scheduled_latency", $3)
    record("schedule_lag", $7)
    record("transaction", $3 - $7)
}

END {
    if (invalid || !NR || NR != count) exit 1
    report("scheduled_latency")
    report("schedule_lag")
    report("transaction")
}
