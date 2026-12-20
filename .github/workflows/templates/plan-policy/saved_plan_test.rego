package saved_plan

import rego.v1

example_plan := {
	"format_version": "1.2",
	"terraform_version": "1.11.8",
	"errored": false,
	"planned_values": {"root_module": {}},
}

test_clean_plan if {
	violations := deny with input as example_plan
	count(violations) == 0
}

test_require_plan if {
	every candidate in [{}, {"version": 4}, object.union(example_plan, {"errored": true})] {
		violations := deny with input as candidate
		count(violations) > 0
	}
}

test_malformed_changes if {
	every change in [{}, {"actions": []}, {"actions": ["unknown"]}] {
		plan := object.union(example_plan, {"resource_changes": [{"address": "terraform_data.x", "type": "terraform_data", "change": change}]})
		violations := deny with input as plan
		"Expected a successful OpenTofu JSON plan" in violations
	}
}

test_reject_destructive_changes if {
	every actions in [["delete"], ["delete", "create"], ["create", "delete"], ["forget"]] {
		resource := {"address": "terraform_data.x", "type": "terraform_data", "change": {"actions": actions}}
		plan := object.union(example_plan, {"resource_changes": [resource]})
		violations := deny with input as plan
		violations == {"Destruction or replacement needs separate operator review"}
	}
}
