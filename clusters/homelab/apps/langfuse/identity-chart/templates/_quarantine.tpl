{{- define "langfuse.quarantineHash" -}}
{{- list (.Files.Get "clickhouse-log-quarantine.xml") (.Files.Get "quarantine-system-logs.sh") | toJson | sha256sum | trunc 10 -}}
{{- end -}}
