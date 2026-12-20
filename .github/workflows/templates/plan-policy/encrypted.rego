package encrypted_plan

import rego.v1

# Check framing only. Successful OpenTofu show proves the plan can be decrypted.
deny contains "Expected an OpenTofu AWS KMS encrypted plan" if not encrypted

encrypted if {
	object.keys(input) == {"encryption_version", "meta", "encrypted_data"}
	input.encryption_version == "v0"
	object.keys(input.meta) == {"key_provider.aws_kms.main"}
	metadata := input.meta["key_provider.aws_kms.main"]
	is_string(metadata)
	base64.is_valid(metadata)
	json.is_valid(base64.decode(metadata))
	kms := json.unmarshal(base64.decode(metadata))
	object.keys(kms) == {"ciphertext_blob"}
	every field in [kms.ciphertext_blob, input.encrypted_data] {
		is_string(field)
		count(field) > 0
		base64.is_valid(field)
	}
}
