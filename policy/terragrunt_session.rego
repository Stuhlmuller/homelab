package main

import rego.v1

deny contains "Terragrunt Apply needs one AWS session covering the entire job within the role maximum" if {
	data.conftest.file.name == "terragrunt-apply.yml"
	not valid_apply_session(input.jobs["terragrunt-apply"])
}

valid_apply_session(job) if {
	steps := [s | some s in job.steps; endswith(split(s.uses, "@")[0], "configure-aws-credentials")]
	count(steps) == 1
	duration := steps[0].with["role-duration-seconds"]
	minutes := job["timeout-minutes"]
	is_number(minutes)
	minutes == floor(minutes)
	minutes > 0
	is_number(duration)
	duration == floor(duration)
	duration >= 900
	# The operator role's OpenTofu test independently verifies the seven-hour limit.
	duration <= 25200
	minutes * 60 <= duration
}
