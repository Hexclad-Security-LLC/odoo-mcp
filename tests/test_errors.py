from odoo_mcp.odoo.errors import (
    OdooAccessError,
    OdooAuthError,
    OdooError,
    OdooValidationError,
    from_fault,
)


def test_auth_error():
    fault = {"data": {"name": "odoo.exceptions.AccessDenied", "message": "bad creds"}}
    err = from_fault(fault)
    assert isinstance(err, OdooAuthError)
    assert "bad creds" in str(err)


def test_access_error():
    fault = {"data": {"name": "odoo.exceptions.AccessError", "message": "no perms"}}
    assert isinstance(from_fault(fault), OdooAccessError)


def test_validation_error():
    fault = {"data": {"name": "odoo.exceptions.ValidationError", "message": "bad domain"}}
    assert isinstance(from_fault(fault), OdooValidationError)


def test_user_error_maps_to_validation():
    fault = {"data": {"name": "odoo.exceptions.UserError", "message": "nope"}}
    assert isinstance(from_fault(fault), OdooValidationError)


def test_unknown_falls_back_to_base():
    fault = {"data": {"name": "something.weird", "message": "??"}}
    err = from_fault(fault)
    assert type(err) is OdooError


def test_empty_fault_has_default_message():
    err = from_fault({})
    assert "Unknown" in str(err)
