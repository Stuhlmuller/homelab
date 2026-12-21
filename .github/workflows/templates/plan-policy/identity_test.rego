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

updater := {
	"apiVersion": "argocd-image-updater.argoproj.io/v1alpha1",
	"kind": "ImageUpdater",
	"metadata": {"name": "test", "namespace": "argocd"},
}

observed_updater := object.union(updater, {"metadata": {"finalizers": ["resources-finalizer.argocd-image-updater.argoproj.io"]}})

updater_noop := {
	"actions": ["no-op"],
	"before": {"manifest": updater, "object": observed_updater},
	"after": {"manifest": updater, "object": observed_updater},
	"after_unknown": {},
}

test_controller_finalizer_unchanged if {
	plan := registration(application, application)
	resource := {
		"address": "kubernetes_manifest.image_updater[0]",
		"mode": "managed",
		"type": "kubernetes_manifest",
		"change": updater_noop,
	}
	both := object.union(plan, {"resource_changes": array.concat(plan.resource_changes, [resource])})
	violations := deny with input as both
	count(violations) == 0
}

test_controller_finalizer_requires_exact_noop if {
	every drift in [
		{"actions": ["update"]},
		{"after": {"object": {"metadata": {"finalizers": []}}}},
		{"after": {"manifest": {"metadata": {"finalizers": []}}}},
		{"after_unknown": {"object": {"metadata": {"finalizers": true}}}},
		{"before": {"object": {"metadata": {"name": "other"}}}},
		{"after": {"object": {"metadata": {"finalizers": ["other"]}}}},
	] {
		not valid_transition(object.union(updater_noop, drift), "test")
	}
	every extra in [{"finalizers": ["other"]}, {"finalizers": ["resources-finalizer.argocd-image-updater.argoproj.io", "other"]}, {"deletionTimestamp": "pending"}] {
		body := object.union(observed_updater, {"metadata": extra})
		side := {"manifest": updater, "object": body}
		not valid_transition({"actions": ["no-op"], "before": side, "after": side, "after_unknown": {}}, "test")
	}
}

updater_edit := object.union(updater_noop, {
	"actions": ["update"],
	"before": {"manifest": {"spec": {"images": ["old"]}}},
	"after": {"manifest": {"spec": {"images": ["new"]}}},
	"after_unknown": {"object": {"metadata": {"finalizers": [false]}, "spec": {"defaults": true}}},
})

test_controller_finalizer_spec_edit if {
	valid_transition(updater_edit, "test")
	not valid_transition(object.remove(updater_edit, ["after_unknown"]), "test")
	every drift in [
		{"after": {"object": {"metadata": {"finalizers": []}}}},
		{"before": {"object": {"metadata": {"finalizers": ["other"]}}}},
		{"after": {"manifest": {"metadata": {"finalizers": []}}}},
		{"after": {"object": {"metadata": {"ownerReferences": [{"name": "other"}]}}}},
		{"after": {"field_manager": [{"force_conflicts": true}]}},
		{"after_unknown": {"object": {"metadata": {"finalizers": [true]}}}},
		{"after_unknown": {"object": {"metadata": true}}},
		{"after_unknown": {"manifest": {"metadata": {"name": true}}}},
		{"after_unknown": {"manifest": {"spec": true}}},
		{"actions": ["delete", "create"]},
	] {
		not valid_transition(object.union(updater_edit, drift), "test")
	}
}
