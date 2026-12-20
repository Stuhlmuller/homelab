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

test_reject_destructive_changes if {
	every actions in [["delete"], ["delete", "create"], ["create", "delete"], ["forget"]] {
		plan := object.union(example_plan, {"resource_changes": [{"change": {"actions": actions}}]})
		violations := deny with input as plan
		count(violations) > 0
	}
}
