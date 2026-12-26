apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: langfuse-local
  annotations:
    argocd.argoproj.io/sync-options: Prune=false,Delete=false
    argocd.argoproj.io/sync-wave: "-2"
provisioner: kubernetes.io/no-provisioner
reclaimPolicy: Retain
volumeBindingMode: Immediate
{{- range $store, $size := dict "postgres" "20Gi" "postgres-debian13" "20Gi" "clickhouse" "100Gi" "valkey" "8Gi" }}
{{- $name := printf "langfuse-%s-local" $store }}
---
apiVersion: v1
kind: PersistentVolume
metadata:
  name: {{ $name }}
  annotations:
    argocd.argoproj.io/sync-options: Prune=false,Delete=false
    argocd.argoproj.io/sync-wave: "-2"
spec:
  accessModes: [ReadWriteOnce]
  capacity:
    storage: {{ $size }}
  claimRef:
    name: {{ $name }}
    namespace: langfuse
  hostPath:
    path: /var/lib/kubelet/{{ $name }}
    type: DirectoryOrCreate
  nodeAffinity:
    required:
      nodeSelectorTerms:
        - matchExpressions:
            - key: kubernetes.io/hostname
              operator: In
              values: [acer]
  persistentVolumeReclaimPolicy: Retain
  storageClassName: langfuse-local
---
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: {{ $name }}
  namespace: langfuse
  annotations:
    argocd.argoproj.io/sync-options: Prune=false,Delete=false
    argocd.argoproj.io/sync-wave: "-2"
spec:
  accessModes: [ReadWriteOnce]
  resources:
    requests:
      storage: {{ $size }}
  storageClassName: langfuse-local
  volumeName: {{ $name }}
{{- end }}
