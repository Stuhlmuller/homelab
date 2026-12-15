{{/* One operator/image-updater supplied full reference; no independently copied pin. */}}
{{- define "kagent.databaseImage" -}}
{{- $ref := required "image.ref must be explicitly supplied when a database workload is enabled" .Values.image.ref -}}
{{- if not (regexMatch "^harbor[.]stinkyboi[.]com/mirror/docker[.]io/library/postgres:18([.][0-9]+)*-bookworm@sha256:[0-9a-f]{64}$" $ref) -}}
{{- fail "image.ref must be an exact digest-pinned Harbor mirror PostgreSQL 18 bookworm reference" -}}
{{- end -}}
{{- $ref -}}
{{- end -}}
