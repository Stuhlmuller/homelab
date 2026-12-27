# Observe callbacks and root requests without printing cookies, URLs or identities.
# kubectl logs -n envoy-gateway-system -l gateway.envoyproxy.io/owning-gateway-name=prowlarr -c envoy --since=1h --tail=-1 -f | jq --unbuffered -R -f scripts/prowlarr-login.jq
# Compare timestamps during a single sign-in. Concurrent sessions can interleave.
fromjson?
| select(.response_code_details == "oauth.logged_in" or .["x-envoy-origin-path"] == "/")
| {
    start_time,
    event: (if .response_code_details == "oauth.logged_in" then "login"
            elif .response_code == 0 then "interrupted"
            elif .duration >= 3000 then "slow root"
            else "root" end),
    status: .response_code,
    duration_ms: .duration,
    response_code_details
  }
