package main

import rego.v1

session_step(seconds) := {
	"uses": "aws-actions/configure-aws-credentials@revision",
	"with": {"role-duration-seconds": seconds},
}

test_explicit_apply_session if {
	valid_apply_session({"timeout-minutes": 90, "steps": [session_step(7200)]})
	valid_apply_session({"timeout-minutes": 420, "steps": [session_step(25200)]})
	every seconds in [null, false, "7200", 899, 3600, 7200.5, 25201] {
		not valid_apply_session({"timeout-minutes": 90, "steps": [session_step(seconds)]})
	}
	every minutes in [null, true, "90", 0, 1.5, 121] {
		not valid_apply_session({"timeout-minutes": minutes, "steps": [session_step(7200)]})
	}
	not valid_apply_session({"timeout-minutes": 90, "steps": []})
	not valid_apply_session({"timeout-minutes": 90, "steps": [session_step(7200), session_step(7200)]})
}
