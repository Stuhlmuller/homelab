package encrypted_plan

import rego.v1

# Check framing only. Successful OpenTofu show proves the plan can be decrypted.
deny contains "Expected an OpenTofu AWS KMS encrypted plan" if not encrypted

encrypted if {
	input.encryption_version == "v0"
	object.keys(input.meta) == {"key_provider.aws_kms.main"}
	every field in [input.meta["key_provider.aws_kms.main"], input.encrypted_data] {
		is_string(field)
		count(field) > 0
		base64.is_valid(field)
	}
}
