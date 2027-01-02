"""Enforce authenticated caller identity and model access."""

from fastapi import HTTPException
from litellm.integrations.custom_logger import CustomLogger
from litellm.proxy._types import LitellmUserRoles
from litellm.proxy.litellm_pre_call_utils import clean_headers
from gateway import BEDROCK_MODELS, FREE_MODEL, LOGGING_OVERRIDES
from native_keys import APPS, provider_api_key


class AppAttribution(CustomLogger):
    async def async_pre_call_hook(self, user_api_key_dict, cache, data, call_type):
        app = user_api_key_dict.key_alias
        is_admin = user_api_key_dict.user_role == LitellmUserRoles.PROXY_ADMIN
        if is_admin:
            app = "operator"
        # Native virtual keys are bound to their own free chat identities.
        elif app in ("agentbox", "phoenix-evaluator"):
            if (user_api_key_dict.user_id != app or call_type != "acompletion"
                    or data.get("model") != FREE_MODEL):
                raise HTTPException(403, "Free chat requires a matching app identity")
        elif app not in APPS:
            raise HTTPException(403, "Missing authenticated app identity")
        # The caller cannot disable telemetry or replace its authenticated identity.
        if LOGGING_OVERRIDES.intersection(data):
            raise HTTPException(400, "Request-level logging overrides are disabled")
        model = data.get("model")
        if model not in (FREE_MODEL, *BEDROCK_MODELS):
            raise HTTPException(400, "Model is not configured for chat completions")
        if model in BEDROCK_MODELS and not is_admin:
            raise HTTPException(403, "Bedrock requires a gateway administrator")
        metadata_key = "litellm_metadata" if call_type == "aresponses" else "metadata"
        metadata = data.setdefault(metadata_key, {})
        if not isinstance(metadata, dict):
            raise HTTPException(400, "metadata must be an object")
        metadata.update(trace_user_id=app, trace_name=app, tags=[f"app:{app}"],
                        trace_metadata={"app": app})
        # LiteLLM snapshots the inbound body before this hook. Provider keys
        # forwarded by apps must survive for inference, but never in that log copy.
        snapshot = data.get("proxy_server_request", {})
        body = snapshot.get("body", {})
        if isinstance(body, dict):
            for key in ("api_key", "aws_access_key_id", "aws_secret_access_key", "aws_session_token"):
                body.pop(key, None)
        # The SDK keeps separate header copies in the request and metadata.
        # Reuse its auth-header filter; also prohibit Langfuse identity overrides.
        for stored in (snapshot, metadata):
            stored["headers"] = {
                key: value for key, value in clean_headers(stored.get("headers", {})).items()
                if not key.lower().startswith("langfuse_")
            }
        if model == FREE_MODEL:
            data["api_key"] = await provider_api_key()
        return data


attribution = AppAttribution()
