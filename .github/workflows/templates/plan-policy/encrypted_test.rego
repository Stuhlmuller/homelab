package encrypted_plan

import rego.v1

test_envelope if {
	valid := {"encryption_version": "v0", "meta": {"key_provider.aws_kms.main": "YWJj"}, "encrypted_data": "YWJj"}
	allowed := deny with input as valid
	count(allowed) == 0
	every invalid in [{}, {"format_version": "1.2"}, object.union(valid, {"encrypted_data": ""}), object.union(valid, {"meta": null}), object.union(valid, {"encryption_version": "other"})] {
		blocked := deny with input as invalid
		count(blocked) == 1
	}
}
