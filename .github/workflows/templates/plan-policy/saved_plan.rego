package saved_plan

import rego.v1

deny contains "Expected a successful OpenTofu JSON plan" if {
	not valid_saved_plan
}

valid_saved_plan if {
	startswith(input.format_version, "1.")
	is_string(input.terraform_version)
	input.errored == false
	is_object(input.planned_values.root_module)
	is_array(object.get(input, "resource_changes", []))
	every resource in object.get(input, "resource_changes", []) {
		is_string(resource.address)
		is_string(resource.type)
		is_array(resource.change.actions)
		count(resource.change.actions) > 0
		every action in resource.change.actions {
			action in {"no-op", "read", "create", "update", "delete", "forget"}
		}
	}
}

deny contains "Destruction or replacement needs separate operator review" if {
	some resource in input.resource_changes
	some action in resource.change.actions
	action in {"delete", "forget"}
}
