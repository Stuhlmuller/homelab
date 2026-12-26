#!/usr/bin/env bash
# Release only the admitted, identified workspace after Cilium has attached.
set -euo pipefail
workspace_kubectl=("${1:-kubectl}" -n agentbox-pilot-a)
box=abx-acer-653a2b45-0
pod=$("${workspace_kubectl[@]}" get pod "$box" -o json)
jq -e '.spec.nodeName == "acer" and .spec.runtimeClassName == "agentbox-runc" and
  .spec.serviceAccountName == "agentbox-runtime" and
  .status.initContainerStatuses[0].name == "initialize-data" and
  .status.initContainerStatuses[0].state.running != null' <<<"$pod" >/dev/null
uid=$(jq -er .metadata.uid <<<"$pod")
ip=$(jq -er .status.podIP <<<"$pod")
"${workspace_kubectl[@]}" get ciliumendpoint "$box" -o json |
  jq -e --arg uid "$uid" --arg ip "$ip" '
    .metadata.ownerReferences[0].uid == $uid and .status.state == "ready" and
    .status.identity.id > 255 and
    any(.status.networking.addressing[]; .ipv4 == $ip) and
    (.status.identity.labels | index("k8s:io.cilium.k8s.policy.serviceaccount=agentbox-runtime") != null)' >/dev/null
"${workspace_kubectl[@]}" get ciliumnetworkpolicy agentbox-isolation agentbox-runtime-egress agentbox-inference -o name
[[ $("${workspace_kubectl[@]}" get pod "$box" -o jsonpath='{.metadata.uid}') == "$uid" ]]
"${workspace_kubectl[@]}" exec "$box" -c initialize-data -- /bin/bash -ec 'kill -USR1 1'
