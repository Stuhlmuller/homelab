{{/* Both upstream Deployments use this single helper. Keep the existing
     account for web and its ServiceAccount manifest. Fail on new callers. */}}
{{- define "langfuse.serviceAccountName" -}}
{{- if hasSuffix "/worker/deployment.yaml" .Template.Name -}}
langfuse-worker
{{- else if or (hasSuffix "/web/deployment.yaml" .Template.Name) (hasSuffix "/templates/serviceaccount.yaml" .Template.Name) -}}
{{- required "Web service account name is required" .Values.langfuse.serviceAccount.name -}}
{{- else -}}
{{- fail (printf "Unexpected Langfuse service account caller %s" .Template.Name) -}}
{{- end -}}
{{- end -}}
