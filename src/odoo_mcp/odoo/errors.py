class OdooError(RuntimeError):
    """Base class for Odoo JSON-RPC failures."""


class OdooAuthError(OdooError):
    """Authentication failed (bad creds or session no longer valid)."""


class OdooAccessError(OdooError):
    """Caller is authenticated but not authorized for the requested op."""


class OdooValidationError(OdooError):
    """Odoo rejected the call (validation, missing fields, bad domain, etc.)."""


def from_fault(fault: dict) -> OdooError:
    data = fault.get("data") or {}
    name = (data.get("name") or "").lower()
    message = data.get("message") or fault.get("message") or "Unknown Odoo error"

    if "accessdenied" in name or "authenticationerror" in name:
        return OdooAuthError(message)
    if "accesserror" in name:
        return OdooAccessError(message)
    if "validationerror" in name or "usererror" in name or "missingerror" in name:
        return OdooValidationError(message)
    return OdooError(message)
