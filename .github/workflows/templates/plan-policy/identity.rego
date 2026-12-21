package saved_plan

import rego.v1

deny contains "State moves and imports require operator review" if {
	some r in input.resource_changes
	object.get(r, "previous_address", null) != null
}

deny contains "State moves and imports require operator review" if {
	some r in input.resource_changes
	object.get(r.change, "importing", null) != null
}

# The registration module supplies the intended Application as a plan variable.
# Also inspect both sides so changing the kind cannot hide an existing owner.
registration_plan if input.variables.manifest.value.kind == "Application"

# Terragrunt mirrors the unit directory under plan.out. A missing or
# misnamed registration must also fail when both manifest copies agree.
registration_unit := match[1] if {
	match := regex.find_all_string_submatch_n(`/plan\.out/apps/([^/]+)/argocd$`, data.conftest.file.dir, 1)[0]
}

registration_plan if registration_unit != ""

deny contains "Argo registration does not match its saved unit" if {
	registration_unit != ""
	object.get(input, ["variables", "manifest", "value", "metadata", "name"], null) != registration_unit
}

registration_plan if {
	some r in input.resource_changes
	r.type == "kubernetes_manifest"
	some side in ["before", "after"]
	r.change[side].manifest.kind in {"Application", "ImageUpdater"}
}

deny contains "Unsafe Argo registration identity, ownership or finalizers" if {
	registration_plan
	not safe_registration
}

safe_registration if {
	app := input.variables.manifest.value
	app.kind == "Application"
	name := app.metadata.name
	is_string(name)
	name != ""
	valid_identity(app, name)
	manifests := [r | some r in input.resource_changes; r.type == "kubernetes_manifest"]
	count([r | some r in manifests; r.change.after.manifest.kind == "Application"]) == 1
	every r in manifests {
		r.mode == "managed"
		valid_transition(r.change, name)
	}
}

valid_identity(m, name) if {
	m.metadata.namespace == "argocd"
	m.metadata.name == name
	object.get(m.metadata, "deletionTimestamp", null) == null
	valid_kind(m)
}

valid_kind(m) if {
	m.kind == "Application"
	m.apiVersion == "argoproj.io/v1alpha1"
	m.metadata.labels["app.kubernetes.io/managed-by"] == "terragrunt"
}

valid_kind(m) if {
	m.kind == "ImageUpdater"
	m.apiVersion == "argocd-image-updater.argoproj.io/v1alpha1"
}

finalizers(m) := [] if object.get(m.metadata, "finalizers", null) == null

finalizers(m) := m.metadata.finalizers if is_array(m.metadata.finalizers)

known_identity(change) if {
	unknown := object.get(change, ["after_unknown", "manifest"], {})
	is_object(unknown)
	object.get(unknown, "kind", false) == false
	fields := object.get(unknown, "metadata", {})
	is_object(fields)
	every key in ["name", "namespace", "deletionTimestamp"] {
		object.get(fields, key, false) == false
	}
	not contains_unknown(object.get(fields, "finalizers", false))
}

contains_unknown(mask) if {
	some _, value in walk(mask)
	value == true
}

valid_transition(change, name) if {
	change.actions == ["create"]
	change.before == null
	known_identity(change)
	valid_identity(change.after.manifest, name)
	finalizers(change.after.manifest) == []
}

valid_transition(change, name) if {
	change.actions in [["no-op"], ["update"]]
	known_identity(change)
	after := change.after.manifest
	valid_identity(after, name)
	every previous in [change.before.manifest, change.before.object] {
		valid_identity(previous, name)
		previous.kind == after.kind
		finalizers(previous) == finalizers(after)
	}
}

# The Image Updater controller owns this finalizer on the observed object.
# The provider omits it from both desired manifests, even on an exact no-op.
valid_transition(change, name) if {
	controller_finalizer_transition(change)
	desired := change.after.manifest
	observed := change.after.object
	desired.kind == "ImageUpdater"
	observed.kind == desired.kind
	valid_identity(desired, name)
	valid_identity(observed, name)
	not "finalizers" in object.keys(desired.metadata)
	finalizers(observed) == ["resources-finalizer.argocd-image-updater.argoproj.io"]
}

controller_finalizer_transition(change) if {
	change.actions == ["no-op"]
	change.before == change.after
	change.after_unknown == {}
}

# Only provider-computed spec defaults may remain unknown. The complete
# identity, metadata, ownership and provider controls must be unchanged.
controller_finalizer_transition(change) if {
	change.actions == ["update"]
	is_object(change.before.manifest.spec)
	is_object(change.after.manifest.spec)
	change.before.manifest.spec != change.after.manifest.spec
	specs := ["/manifest/spec", "/object/spec"]
	json.remove(change.before, specs) == json.remove(change.after, specs)
	is_object(change.after_unknown)
	not contains_unknown(json.remove(change.after_unknown, ["/object/spec"]))
}
