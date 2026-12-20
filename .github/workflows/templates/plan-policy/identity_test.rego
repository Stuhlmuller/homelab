package saved_plan

import rego.v1

application := {
	"apiVersion": "argoproj.io/v1alpha1",
	"kind": "Application",
	"metadata": {"name": "test", "namespace": "argocd", "labels": {"app.kubernetes.io/managed-by": "terragrunt"}},
}

registration(before, after) := object.union(example_plan, {
	"variables": {"manifest": {"value": application}},
	"resource_changes": [{
		"address": "kubernetes_manifest.this", "mode": "managed", "type": "kubernetes_manifest",
		"change": {"actions": ["update"], "before": {"manifest": before, "object": before}, "after": {"manifest": after}},
	}],
})

test_retained_finalizers if {
	finalized := object.union(application, {"metadata": {"finalizers": ["resources-finalizer.argocd.argoproj.io"]}})
	every m in [application, finalized] {
		violations := deny with input as registration(m, m)
		count(violations) == 0
	}
}

test_reject_identity_drift if {
	every metadata in [{"finalizers": ["cascade"]}, {"name": "other"}, {"namespace": "other"}, {"deletionTimestamp": "pending"}, {"labels": null}] {
		m := object.union(application, {"metadata": metadata})
		every plan in [registration(m, application), registration(application, m)] {
			violations := deny with input as plan
			count(violations) == 1
		}
	}
}

test_missing_registration if {
	plan := registration(application, application)
	violations := deny with input as object.union(plan, {"resource_changes": []})
	count(violations) == 1
}

test_reject_unknown_finalizers_or_state_transfers if {
	plan := registration(application, application)
	every extra in [{"previous_address": "old"}, {"change": {"importing": {"id": "id"}}}, {"change": {"after_unknown": {"manifest": {"metadata": {"finalizers": true}}}}}] {
		r := object.union(plan.resource_changes[0], extra)
		violations := deny with input as object.union(plan, {"resource_changes": [r]})
		count(violations) == 1
	}
}

test_registration_matches_unit if {
	plan := registration(application, application)
	matching := deny with input as plan with data.conftest.file as {"dir": "/tmp/plan.out/apps/test/argocd"}
	count(matching) == 0
	every candidate in [plan, example_plan] {
		mismatch := deny with input as candidate with data.conftest.file as {"dir": "/tmp/plan.out/apps/other/argocd"}
		"Argo registration does not match its saved unit" in mismatch
	}
}
